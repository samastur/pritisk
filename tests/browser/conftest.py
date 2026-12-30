"""Fixtures for the tests that drive a real browser."""

import socket
from collections.abc import Iterator

import pytest
from django.conf import settings
from django.test import Client
from playwright.sync_api import BrowserContext, Page
from pytest_django.live_server_helper import LiveServer

from pritisk.accounts.models import User


@pytest.fixture(scope="session", autouse=True)
def _test_database_before_playwright(django_db_setup: None) -> None:
    """Create the test database while no event loop is running yet."""


@pytest.fixture(scope="session", autouse=True)
def _no_name_lookup() -> Iterator[None]:
    """Start the live server without asking DNS what this computer is called.

    Python's HTTP server does so and never uses the answer here. Where
    nothing replies, every worker would wait half a minute.
    """
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(socket, "getfqdn", lambda name="": name)
        yield


@pytest.fixture(scope="package", autouse=True)
def _allow_the_orm_beside_playwright() -> Iterator[None]:
    """Let Django's ORM run on the thread of Playwright's event loop.

    That is safe here: a test and the live server never use a connection
    at the same time. It holds for this package only, so the rest of the
    suite keeps Django's check.
    """
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
        yield


@pytest.fixture(autouse=True)
def _fail_soon(context: BrowserContext) -> None:
    """Give up after ten seconds instead of thirty; the pages are local."""
    context.set_default_timeout(10_000)


@pytest.fixture
def cara(transactional_db: None) -> User:
    """A user with committed data, which the live server can see."""
    return User.objects.create_user("Cara")


@pytest.fixture
def cara_page(page: Page, live_server: LiveServer, cara: User) -> Iterator[Page]:
    """A browser in which Cara is signed in, not yet on any page.

    Fails the test if a page logs an error or breaks the security policy.
    """
    client = Client()
    client.force_login(cara, "pritisk.accounts.backends.LoginCodeBackend")
    name = settings.SESSION_COOKIE_NAME
    page.context.add_cookies(
        [{"name": name, "value": client.cookies[name].value, "url": live_server.url}]
    )
    problems: list[str] = []
    page.on("pageerror", lambda error: problems.append(str(error)))
    page.on(
        "console",
        lambda message: (
            problems.append(message.text)
            if message.type == "error" and "Failed to load resource" not in message.text
            else None
        ),
    )
    yield page
    assert problems == []
