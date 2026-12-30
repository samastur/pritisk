from pathlib import Path

import pytest
from pytest_django import Settings


@pytest.fixture(autouse=True)
def _ops_paths(settings: Settings, tmp_path: Path) -> None:
    """Give every test its own history file and snapshot folder."""
    settings.PRITISK_RELEASES_FILE = tmp_path / "releases.json"
    settings.PRITISK_BACKUP_PATH = tmp_path / "backups"
    settings.PRITISK_RELEASE = "v2.0.0"
