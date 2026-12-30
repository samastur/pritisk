from pathlib import Path

import pytest
from django.core.management import CommandError, call_command

from pritisk.core.management.commands import export_openapi


def test_the_committed_schema_is_current() -> None:
    """The file clients are generated from matches the running API."""
    call_command("export_openapi", "--check")


def test_a_stale_schema_is_reported_and_then_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The check fails until the command has been run."""
    path = tmp_path / "openapi.json"
    monkeypatch.setattr(export_openapi, "SCHEMA_PATH", path)
    with pytest.raises(CommandError, match="out of date"):
        call_command("export_openapi", "--check")
    call_command("export_openapi")
    call_command("export_openapi", "--check")
    assert path.read_text("utf-8") == export_openapi.render_schema()
