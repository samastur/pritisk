import pytest
from django.template.loader import render_to_string
from django.test import Client


def test_crawlers_are_kept_out(client: Client) -> None:
    """Nothing in a health diary is meant to be found."""
    response = client.get("/robots.txt")
    assert response.content.decode() == "User-agent: *\nDisallow: /\n"


@pytest.mark.django_db
def test_pages_allow_only_our_own_scripts(client: Client) -> None:
    """The content security policy covers every page, the admin included."""
    response = client.get("/admin/login/")
    assert response.status_code == 200
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]


@pytest.mark.django_db
def test_an_unknown_address_gets_a_friendly_page(client: Client) -> None:
    """The 404 page renders with the usual layout."""
    response = client.get("/nothing-here/")
    assert response.status_code == 404
    assert "There is nothing at this address." in response.content.decode()


def test_the_error_page_stands_on_its_own() -> None:
    """It renders without a request, a user or a database."""
    assert "Something went wrong" in render_to_string("500.html")
