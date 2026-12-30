from django.test import Client

from pritisk.accounts.models import User


def test_strangers_are_sent_to_sign_in(client: Client) -> None:
    """The front page belongs to signed-in users."""
    assert client.get("/").headers["Location"] == "/login/?next=/"


def test_the_page_tells_its_scripts_what_they_need(
    ana_client: Client, ana: User
) -> None:
    """The address of the API, the time zone and a CSRF token."""
    page = ana_client.get("/").content.decode()
    assert 'data-api="/api/readings/"' in page
    assert f'data-time-zone="{ana.time_zone}"' in page
    assert "data-csrf-token=" in page


def test_nothing_on_the_page_breaks_the_security_policy(ana_client: Client) -> None:
    """No inline scripts or styles, which the browser would ignore."""
    page = ana_client.get("/").content.decode()
    assert "style=" not in page
    assert page.count("<script") == page.count("<script src=")


def test_signing_in_leads_to_the_readings(client: Client, ana: User) -> None:
    """The front page is where everybody starts."""
    response = client.post("/login/", {"login_code": ana.issue_login_code()})
    assert response.headers["Location"] == "/"
