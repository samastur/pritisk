from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.recorder import MigrationRecorder
from pytest_django import Settings

from pritisk.ops import history, schema

pytestmark = pytest.mark.django_db

FUTURE = ("admin", "0099_from_the_future")


def test_applied_leaves_names_the_newest_migration_of_every_app() -> None:
    """That is what a release is recorded with."""
    loader = MigrationLoader(connection)
    assert schema.applied_leaves() == dict(sorted(loader.graph.leaf_nodes()))


def test_a_fully_migrated_database_has_no_unknown_migrations() -> None:
    """The usual case."""
    assert schema.unknown_applied() == []


def test_a_migration_from_a_newer_release_is_reported() -> None:
    """By its app and name."""
    MigrationRecorder(connection).record_applied(*FUTURE)
    assert schema.unknown_applied() == ["admin.0099_from_the_future"]


def test_check_schema_passes_on_a_normal_database() -> None:
    """The start goes on."""
    out = StringIO()
    call_command("check_schema", stdout=out)
    assert "known to this release" in out.getvalue()


def test_check_schema_refuses_a_database_from_a_newer_release() -> None:
    """Older code could damage it."""
    MigrationRecorder(connection).record_applied(*FUTURE)
    with pytest.raises(CommandError, match="PRT-OPS-0001"):
        call_command("check_schema")


def test_record_release_records_a_first_deploy() -> None:
    """Along with its migrations."""
    call_command("record_release", stdout=StringIO())
    current = history.current()
    assert current is not None
    assert (current.release, current.kind) == ("v2.0.0", "deploy")
    assert current.migrations == schema.applied_leaves()


def test_record_release_ignores_a_restart_of_the_same_release() -> None:
    """The history lists changes, not starts."""
    call_command("record_release", stdout=StringIO())
    call_command("record_release", stdout=StringIO())
    assert len(history.load()) == 1


def test_record_release_calls_a_return_to_an_earlier_release_a_deploy(
    settings: Settings,
) -> None:
    """Only rollback_to knows of a rollback, and records it itself."""
    history.append("v1.0.0", "deploy", {})
    history.append("v2.0.0", "deploy", {})
    settings.PRITISK_RELEASE = "v1.0.0"

    call_command("record_release", stdout=StringIO())

    current = history.current()
    assert current is not None
    assert (current.release, current.kind) == ("v1.0.0", "deploy")
