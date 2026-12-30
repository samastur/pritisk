from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from pytest_django import Settings

from pritisk.ops import history


def test_releases_lists_the_history_and_the_snapshots(settings: Settings) -> None:
    """Both are needed to choose what to go back to."""
    history.append("v1.0.0", "deploy", {})
    settings.PRITISK_BACKUP_PATH.mkdir()
    name = "20260924T100000.000000Z-v1.0.0-manual.sqlite3"
    (settings.PRITISK_BACKUP_PATH / name).write_bytes(b"")

    out = StringIO()
    call_command("releases", stdout=out)

    assert "v1.0.0" in out.getvalue()
    assert name in out.getvalue()


def test_releases_current_prints_only_the_release() -> None:
    """The deploy script reads it."""
    history.append("v1.0.0", "deploy", {})
    out = StringIO()
    call_command("releases", "--current", stdout=out)
    assert out.getvalue() == "v1.0.0\n"


def test_releases_current_without_a_history_is_a_coded_error() -> None:
    """An empty answer would mislead the script."""
    with pytest.raises(CommandError, match="PRT-OPS-0008"):
        call_command("releases", "--current")
