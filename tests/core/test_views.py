import pytest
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
