import re

import pytest
from django.test import Client

from pritisk.accounts.models import ApiToken, User


def _secret(html: str) -> str:
    """Return the secret a page shows."""
    match = re.search(r'<output id="secret-value">(.*?)</output>', html)
    assert match
    return match[1]


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/account/"),
        ("post", "/account/time-zone/"),
        ("post", "/account/login-code/"),
        ("post", "/account/tokens/"),
        ("post", "/account/tokens/1/revoke/"),
    ],
)
@pytest.mark.django_db
def test_strangers_are_sent_to_sign_in(client: Client, method: str, path: str) -> None:
    """Every account view needs a signed-in user."""
    response = getattr(client, method)(path)
    assert response.status_code == 302
    assert response.headers["Location"].startswith("/login/")


def test_changing_the_time_zone(ana_client: Client, ana: User) -> None:
    """A known place is saved."""
    ana_client.post("/account/time-zone/", {"time_zone": "America/New_York"})
    ana.refresh_from_db()
    assert ana.time_zone == "America/New_York"


def test_a_made_up_time_zone_is_refused(ana_client: Client, ana: User) -> None:
    """The page comes back with an error and nothing changes."""
    response = ana_client.post("/account/time-zone/", {"time_zone": "Mars/Olympus"})
    assert response.status_code == 422
    assert "errorlist" in response.content.decode()
    ana.refresh_from_db()
    assert ana.time_zone == "Europe/Ljubljana"


def test_replacing_the_code_signs_out_everyone_else(
    ana_client: Client, ana: User
) -> None:
    """This browser stays, others go, and the old code is dead."""
    old_code = ana.issue_login_code()
    here, elsewhere = Client(), Client()
    assert here.login(login_code=old_code)
    assert elsewhere.login(login_code=old_code)

    page = here.post("/account/login-code/", follow=True).content.decode()

    assert here.get("/account/").status_code == 200
    assert elsewhere.get("/account/").status_code == 302
    assert not Client().login(login_code=old_code)
    assert Client().login(login_code=_secret(page))


def test_a_new_secret_is_shown_only_once(ana_client: Client) -> None:
    """Reloading the page does not bring it back, nor does the cache."""
    first = ana_client.post("/account/login-code/", follow=True)
    assert "secret-value" in first.content.decode()
    assert "no-store" in first.headers["Cache-Control"]
    assert "secret-value" not in ana_client.get("/account/").content.decode()


def test_administrators_have_no_code_to_replace(
    boss_client: Client, boss: User
) -> None:
    """They get a link to change their password instead."""
    assert "/admin/password_change/" in boss_client.get("/account/").content.decode()
    boss_client.post("/account/login-code/")
    boss.refresh_from_db()
    assert boss.login_code_hash is None
    assert boss_client.get("/account/").status_code == 200


def test_creating_a_token(ana_client: Client, ana: User) -> None:
    """The page shows the token that was stored as a hash."""
    page = ana_client.post(
        "/account/tokens/", {"name": "Watch"}, follow=True
    ).content.decode()
    token = ApiToken.objects.get(user=ana)
    assert token.name == "Watch"
    assert token.token_hash == ApiToken.hash_token(_secret(page))


def test_a_new_token_is_shown_among_the_tokens(ana_client: Client) -> None:
    """Once, in the section the browser is sent to, and never again."""
    response = ana_client.post("/account/tokens/", {"name": "Watch"})
    assert response.headers["Location"] == "/account/#tokens"
    page = ana_client.get("/account/").content.decode()
    before, tokens = page.split('id="tokens"')
    assert ApiToken.PREFIX not in before
    assert tokens.count(ApiToken.PREFIX) == 1
    assert _secret(tokens).startswith(ApiToken.PREFIX)
    assert "secret-value" not in ana_client.get("/account/").content.decode()


def test_a_token_needs_a_name(ana_client: Client, ana: User) -> None:
    """Otherwise nobody would know which one to revoke."""
    assert ana_client.post("/account/tokens/", {"name": " "}).status_code == 422
    assert not ApiToken.objects.filter(user=ana).exists()


def test_revoking_a_token(ana_client: Client, ana: User) -> None:
    """A revoked token is gone."""
    token = ApiToken.issue(ana, "Watch")[0]
    ana_client.post(f"/account/tokens/{token.pk}/revoke/")
    assert not ApiToken.objects.filter(user=ana).exists()


def test_nobody_can_revoke_or_see_another_users_token(
    ana_client: Client, bor: User
) -> None:
    """Somebody else's token might as well not exist."""
    token = ApiToken.issue(bor, "Bor's watch")[0]
    assert "Bor&#x27;s watch" not in ana_client.get("/account/").content.decode()
    response = ana_client.post(f"/account/tokens/{token.pk}/revoke/")
    assert response.status_code == 404
    assert ApiToken.objects.filter(user=bor).exists()
