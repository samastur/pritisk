import re

from django.contrib.messages import get_messages
from django.http import HttpRequest
from django.test import Client

from pritisk.accounts.models import ApiToken, User

USERS = "/admin/accounts/user/"


def _message(request: HttpRequest) -> str:
    """Return the text of everything the admin has to say."""
    return " ".join(str(message) for message in get_messages(request))


def _code(text: str) -> str:
    """Pick the login code out of a message."""
    match = re.search(r"(?:[0-9A-Z]{5}-){5}[0-9A-Z]{5}", text)
    assert match
    return match[0]


def test_a_new_account_gets_a_code_that_works(boss_client: Client) -> None:
    """Creating an account needs a name and shows a code."""
    response = boss_client.post(
        f"{USERS}add/", {"username": "Ana", "time_zone": "Europe/Ljubljana"}
    )
    code = _code(_message(response.wsgi_request))
    client = Client()
    assert client.login(login_code=code)
    assert client.session["_auth_user_id"] == str(User.objects.get(username="Ana").pk)


def test_issuing_a_new_code_replaces_a_lost_one(
    boss_client: Client, ana_client: Client, ana: User
) -> None:
    """The old code and the sessions it opened stop working."""
    response = boss_client.post(
        USERS, {"action": "issue_login_code", "_selected_action": [ana.pk]}
    )
    assert Client().login(login_code=_code(_message(response.wsgi_request)))
    assert ana_client.get("/account/").status_code == 302


def test_staff_are_not_given_codes(boss_client: Client, boss: User) -> None:
    """The action explains instead of failing."""
    response = boss_client.post(
        USERS, {"action": "issue_login_code", "_selected_action": [boss.pk]}
    )
    assert "signs in with a password" in _message(response.wsgi_request)


def test_editing_an_account_keeps_its_code(boss_client: Client, ana: User) -> None:
    """Only a new account or an explicit request issues a code."""
    code = ana.issue_login_code()
    page = boss_client.get(f"{USERS}{ana.pk}/change/")
    assert page.status_code == 200
    assert str(ana.login_code_hash) not in page.content.decode()
    boss_client.post(
        f"{USERS}{ana.pk}/change/",
        {"username": "Ana B.", "time_zone": "Europe/Ljubljana", "is_active": "on"},
    )
    ana.refresh_from_db()
    assert ana.username == "Ana B."
    assert Client().login(login_code=code)


def test_tokens_can_be_revoked_but_not_made(boss_client: Client, ana: User) -> None:
    """An administrator can clean up but not act as somebody else."""
    token = ApiToken.issue(ana, "Watch")[0]
    tokens = "/admin/accounts/apitoken/"
    assert "Watch" in boss_client.get(tokens).content.decode()
    assert boss_client.get(f"{tokens}add/").status_code == 403
    boss_client.post(f"{tokens}{token.pk}/delete/", {"post": "yes"})
    assert not ApiToken.objects.filter(user=ana).exists()


def test_ordinary_users_cannot_open_the_admin(ana_client: Client) -> None:
    """A login code leads nowhere near it."""
    assert ana_client.get("/admin/").status_code == 302
