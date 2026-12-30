from datetime import UTC, datetime

import pytest
from django.test import Client

from pritisk.accounts.models import User


@pytest.fixture
def ana(db: None) -> User:
    """An ordinary user, in Ljubljana."""
    return User.objects.create_user("Ana")


@pytest.fixture
def bor(db: None) -> User:
    """Another ordinary user, whose data Ana must never see."""
    return User.objects.create_user("Bor")


@pytest.fixture
def boss(db: None) -> User:
    """The administrator."""
    return User.objects.create_superuser("boss", "a-long-enough-passphrase")


@pytest.fixture
def ana_client(client: Client, ana: User) -> Client:
    """A browser that Ana signed in with her code."""
    assert client.login(login_code=ana.issue_login_code())
    return client


@pytest.fixture
def boss_client(boss: User) -> Client:
    """A browser that the administrator signed in with a password."""
    client = Client()
    assert client.login(username="boss", password="a-long-enough-passphrase")
    return client


@pytest.fixture
def now(monkeypatch: pytest.MonkeyPatch) -> datetime:
    """Stop the clock on a winter morning: 09:00 in Ljubljana."""
    moment = datetime(2027, 1, 5, 8, 0, tzinfo=UTC)
    monkeypatch.setattr("django.utils.timezone.now", lambda: moment)
    return moment
