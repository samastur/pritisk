from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from pritisk.accounts.models import ApiToken, User


def test_a_new_user_gets_the_default_time_zone(ana: User) -> None:
    """The time zone comes from the settings."""
    assert ana.time_zone == "Europe/Ljubljana"
    assert ana.zone.key == "Europe/Ljubljana"


@pytest.mark.parametrize("name", ["Mars/Olympus", "../etc/passwd", ""])
def test_an_unknown_time_zone_is_refused(ana: User, name: str) -> None:
    """Only names from the time zone database are valid."""
    ana.time_zone = name
    with pytest.raises(ValidationError):
        ana.full_clean()


@pytest.mark.django_db
def test_a_user_needs_a_name() -> None:
    """An account without a name could not be told apart in the admin."""
    with pytest.raises(ValueError, match="username"):
        User.objects.create_user("")


def test_the_login_code_is_not_stored(ana: User) -> None:
    """Only its hash is."""
    raw = ana.issue_login_code()
    stored = User.objects.filter(pk=ana.pk).values().get()
    assert raw not in {str(value) for value in stored.values()}
    assert stored["login_code_hash"]


def test_staff_cannot_have_a_login_code(boss: User) -> None:
    """A code must never open the admin."""
    with pytest.raises(ValueError, match="password"):
        boss.issue_login_code()


@pytest.mark.parametrize("update_fields", [None, ["is_staff"]])
def test_becoming_staff_drops_the_login_code(
    ana: User, update_fields: list[str] | None
) -> None:
    """Promotion closes the way in that a code would leave open."""
    ana.issue_login_code()
    ana.is_staff = True
    ana.save(update_fields=update_fields)
    ana.refresh_from_db()
    assert ana.login_code_hash is None
    assert ana.login_code_created_at is None


def test_a_token_is_recognisable_and_not_stored(ana: User) -> None:
    """The prefix tells it from a login code; the database has a hash."""
    token, raw = ApiToken.issue(ana, "Watch")
    assert raw.startswith("pritisk_")
    assert len(raw) > 50
    assert token.token_hash == ApiToken.hash_token(raw)
    assert str(token) == "Watch (Ana)"


def test_token_use_is_noted_at_most_once_a_minute(ana: User) -> None:
    """Reading through the API should not mean writing each time."""
    token = ApiToken.issue(ana, "Watch")[0]
    token.touch()
    first = token.last_used_at
    token.touch()
    assert token.last_used_at == first

    token.last_used_at = timezone.now() - timedelta(minutes=2)
    token.touch()
    token.refresh_from_db()
    assert token.last_used_at is not None
    assert token.last_used_at > timezone.now() - timedelta(seconds=30)
