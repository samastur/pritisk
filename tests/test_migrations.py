from io import StringIO
from pathlib import Path

import pytest
from django.apps import apps
from django.core.management import call_command

from tests.support import run_manage

PROJECT_APPS = sorted(
    config.label
    for config in apps.get_app_configs()
    if config.name.startswith("pritisk.")
    and (Path(config.path) / "migrations").is_dir()
)


@pytest.mark.django_db
def test_no_migration_is_missing() -> None:
    """Every model change has its migration."""
    out = StringIO()
    call_command("makemigrations", "--check", "--dry-run", stdout=out)
    assert "No changes detected" in out.getvalue()


@pytest.mark.parametrize("app", PROJECT_APPS)
def test_every_migration_can_be_reversed(tmp_path: Path, app: str) -> None:
    """A migration without a reverse makes every rollback past it fail."""
    run_manage("migrate", "--no-input", data_dir=tmp_path)
    run_manage("migrate", app, "zero", "--no-input", data_dir=tmp_path)
    run_manage("migrate", "--no-input", data_dir=tmp_path)
