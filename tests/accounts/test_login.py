import pytest
from django.contrib.auth import authenticate
from django.test import Client
from django.urls import reverse

from pritisk.accounts.models import ApiToken, User

LOGIN = "/login/"


def test_a_code_signs_its_owner_in(client: Client, ana: User) -> None:
    """The code alone is enough, however it was typed."""
    raw = ana.issue_login_code()
    response = client.post(LOGIN, {"login_code": raw.lower().replace("-", " ")})
    assert response.status_code == 302
    assert client.session["_auth_user_id"] == str(ana.pk)


@pytest.mark.parametrize("code", ["", "AAAAA-AAAAA-AAAAA-AAAAA-AAAAA-AAAAA", "x" * 500])
def test_a_wrong_code_does_not(client: Client, ana: User, code: str) -> None:
    """Nobody is signed in and the page says so."""
    ana.issue_login_code()
    response = client.post(LOGIN, {"login_code": code})
    assert response.status_code == 200
    assert "errorlist" in response.content.decode()
    assert "_auth_user_id" not in client.session


def test_an_api_token_is_not_a_login_code(client: Client, ana: User) -> None:
    """The two kinds of secret never stand in for each other."""
    raw = ApiToken.issue(ana, "Watch")[1]
    client.post(LOGIN, {"login_code": raw})
    assert "_auth_user_id" not in client.session


def test_a_disabled_account_cannot_sign_in(ana: User) -> None:
    """Switching an account off beats a valid code."""
    raw = ana.issue_login_code()
    User.objects.filter(pk=ana.pk).update(is_active=False)
    assert authenticate(login_code=raw) is None


def test_a_code_never_opens_a_staff_account(ana: User) -> None:
    """Not even if the database were to hold one."""
    raw = ana.issue_login_code()
    User.objects.filter(pk=ana.pk).update(is_staff=True)
    assert authenticate(login_code=raw) is None


def test_signing_in_returns_to_the_page_asked_for(client: Client, ana: User) -> None:
    """Only to a page of ours, though."""
    raw = ana.issue_login_code()
    response = client.post(LOGIN, {"login_code": raw, "next": "/account/"})
    assert response.headers["Location"] == "/account/"
    client.logout()
    response = client.post(LOGIN, {"login_code": raw, "next": "https://evil.example/"})
    assert "evil" not in response.headers["Location"]


def test_the_login_page_leads_administrators_to_theirs(client: Client) -> None:
    """The password form is one click away."""
    response = client.get(LOGIN)
    assert f"{reverse('admin:login')}?next=/" in response.content.decode()


def test_an_administrator_signs_in_with_a_password(client: Client, boss: User) -> None:
    """And lands in the app when that is where they came from."""
    response = client.post(
        f"{reverse('admin:login')}?next=/account/",
        {"username": "boss", "password": "a-long-enough-passphrase"},
    )
    assert response.headers["Location"] == "/account/"
    assert client.get("/account/").status_code == 200


def test_signing_out(ana_client: Client) -> None:
    """Signing out ends the session."""
    ana_client.post("/logout/")
    assert ana_client.get("/account/").status_code == 302
