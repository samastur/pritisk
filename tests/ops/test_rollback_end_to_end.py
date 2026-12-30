import json
from pathlib import Path
from typing import Any

from tests.support import run_manage

HAS_SCRATCH = (
    "from django.db import connection; "
    "print('scratch' in connection.introspection.table_names())"
)
MAKE_SCRATCH = (
    "from django.db import connection; "
    "connection.cursor().execute('CREATE TABLE scratch (x)')"
)


def _history(tmp_path: Path) -> list[dict[str, Any]]:
    """Read the history as it is on disk."""
    return json.loads((tmp_path / "releases.json").read_text(encoding="utf-8"))


def _pretend_an_earlier_release(tmp_path: Path, **leaves: str | None) -> None:
    """Record v1.0.0 before the current v2.0.0, at the given migrations."""
    [current] = _history(tmp_path)
    earlier = {
        **current,
        "release": "v1.0.0",
        "migrations": {**current["migrations"], **leaves},
    }
    for app, name in list(earlier["migrations"].items()):
        if name is None:
            del earlier["migrations"][app]
    (tmp_path / "releases.json").write_text(
        json.dumps([earlier, current]), encoding="utf-8"
    )


def _deployed(tmp_path: Path) -> None:
    """Set up a database that v2.0.0 runs on."""
    run_manage("migrate", "--no-input", data_dir=tmp_path)
    run_manage("record_release", data_dir=tmp_path, env={"PRITISK_RELEASE": "v2.0.0"})


def test_rollback_migrates_down_to_the_recorded_state(tmp_path: Path) -> None:
    """After taking a snapshot."""
    _deployed(tmp_path)
    _pretend_an_earlier_release(tmp_path, admin="0002_logentry_remove_auto_add")

    run_manage(
        "rollback_to", "v1.0.0", data_dir=tmp_path, env={"PRITISK_RELEASE": "v2.0.0"}
    )

    shown = run_manage("showmigrations", "admin", data_dir=tmp_path).stdout
    assert "[X] 0002_logentry_remove_auto_add" in shown
    assert "[ ] 0003_logentry_add_action_flag_choices" in shown
    names = [path.name for path in (tmp_path / "backups").iterdir()]
    assert any(name.endswith("-v2.0.0-pre-rollback.sqlite3") for name in names)


def test_rollback_records_the_target_so_its_startup_has_nothing_to_do(
    tmp_path: Path,
) -> None:
    """The older release must not snapshot or record anything itself."""
    _deployed(tmp_path)
    _pretend_an_earlier_release(tmp_path, admin="0002_logentry_remove_auto_add")
    run_manage(
        "rollback_to", "v1.0.0", data_dir=tmp_path, env={"PRITISK_RELEASE": "v2.0.0"}
    )
    last = _history(tmp_path)[-1]
    assert (last["release"], last["kind"]) == ("v1.0.0", "rollback")
    assert last["migrations"]["admin"] == "0002_logentry_remove_auto_add"

    # What the older release's entrypoint then runs:
    v1 = {"PRITISK_RELEASE": "v1.0.0"}
    run_manage(
        "backup",
        "--reason",
        "pre-release",
        "--if-new-release",
        data_dir=tmp_path,
        env=v1,
    )
    run_manage("record_release", data_dir=tmp_path, env=v1)

    assert len(_history(tmp_path)) == 3
    assert len(list((tmp_path / "backups").iterdir())) == 1


def test_rollback_unapplies_an_app_the_earlier_release_did_not_have(
    tmp_path: Path,
) -> None:
    """All of its migrations go."""
    _deployed(tmp_path)
    _pretend_an_earlier_release(tmp_path, readings=None)

    run_manage(
        "rollback_to", "v1.0.0", data_dir=tmp_path, env={"PRITISK_RELEASE": "v2.0.0"}
    )

    shown = run_manage("showmigrations", "readings", data_dir=tmp_path).stdout
    assert "[X]" not in shown


def test_restore_puts_the_snapshot_back_and_records_it(tmp_path: Path) -> None:
    """What was added since is gone."""
    _deployed(tmp_path)
    run_manage("backup", data_dir=tmp_path)
    [snapshot] = [path.name for path in (tmp_path / "backups").iterdir()]
    run_manage("shell", "--no-imports", "-c", MAKE_SCRATCH, data_dir=tmp_path)

    run_manage("restore", snapshot, data_dir=tmp_path)

    shown = run_manage(
        "shell", "--no-imports", "-c", HAS_SCRATCH, data_dir=tmp_path
    ).stdout
    assert shown.strip() == "False"
    last = _history(tmp_path)[-1]
    assert (last["release"], last["kind"]) == ("v2.0.0", "restore")


def test_restore_earliest_since_undoes_a_failed_release(tmp_path: Path) -> None:
    """The deploy script knows only when it began."""
    _deployed(tmp_path)
    run_manage(
        "backup",
        "--reason",
        "pre-release",
        "--if-new-release",
        data_dir=tmp_path,
        env={"PRITISK_RELEASE": "v3.0.0"},
    )
    run_manage("shell", "--no-imports", "-c", MAKE_SCRATCH, data_dir=tmp_path)

    run_manage("restore", "--earliest-since", "20000101T000000Z", data_dir=tmp_path)

    shown = run_manage(
        "shell", "--no-imports", "-c", HAS_SCRATCH, data_dir=tmp_path
    ).stdout
    assert shown.strip() == "False"


def test_restore_earliest_since_with_nothing_newer_changes_nothing(
    tmp_path: Path,
) -> None:
    """The release may have failed before its snapshot."""
    _deployed(tmp_path)
    result = run_manage(
        "restore", "--earliest-since", "29991231T000000Z", data_dir=tmp_path
    )
    assert "nothing to restore" in result.stdout
    assert _history(tmp_path)[-1]["kind"] == "deploy"


# Reverse one migration for real, then fail on the next, as a reverse
# AlterField to NOT NULL does when null rows exist.
FAIL_ON_SECOND_REVERSAL = """
from unittest import mock
from django.core.management import call_command
from django.db.migrations.executor import MigrationExecutor
real = MigrationExecutor.unapply_migration
calls = []
def flaky(self, state, migration, fake=False):
    calls.append(migration)
    if len(calls) == 2:
        raise RuntimeError("reverse failed")
    return real(self, state, migration, fake=fake)
with mock.patch.object(MigrationExecutor, "unapply_migration", flaky):
    call_command("rollback_to", "v1.0.0")
"""


def test_a_failed_migrate_down_puts_the_database_back(tmp_path: Path) -> None:
    """One reversal succeeds and the next fails."""
    _deployed(tmp_path)
    _pretend_an_earlier_release(tmp_path, admin="0001_initial")

    result = run_manage(
        "shell",
        "--no-imports",
        "-c",
        FAIL_ON_SECOND_REVERSAL,
        data_dir=tmp_path,
        env={"PRITISK_RELEASE": "v2.0.0"},
        check=False,
    )

    assert result.returncode != 0
    assert "PRT-OPS-0011" in result.stderr
    shown = run_manage("showmigrations", "admin", data_dir=tmp_path).stdout
    assert "[X] 0003_logentry_add_action_flag_choices" in shown
    last = _history(tmp_path)[-1]
    assert (last["release"], last["kind"]) == ("v2.0.0", "restore")
