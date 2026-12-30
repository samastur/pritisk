from pathlib import Path

import pytest

from tests.support import run_manage

PROD = "pritisk.settings.prod"
GOOD_ENV = {
    "PRITISK_SECRET_KEY": "x" * 60 + "0123456789",
    "PRITISK_ALLOWED_HOSTS": "pritisk.example.com",
}


def test_the_deployment_check_passes(tmp_path: Path) -> None:
    """Django's own deployment checks have nothing to say."""
    result = run_manage(
        "check",
        "--deploy",
        "--fail-level",
        "WARNING",
        data_dir=tmp_path,
        env=GOOD_ENV,
        settings_module=PROD,
    )
    assert "no issues" in result.stdout


@pytest.mark.parametrize("missing", sorted(GOOD_ENV))
def test_production_refuses_to_start_without_its_secrets(
    tmp_path: Path, missing: str
) -> None:
    """A missing variable is named, rather than replaced by a default."""
    env = {name: value for name, value in GOOD_ENV.items() if name != missing}
    result = run_manage(
        "check", data_dir=tmp_path, env=env, settings_module=PROD, check=False
    )
    assert result.returncode != 0
    assert missing in result.stderr


@pytest.mark.parametrize(("declared", "expected"), [("1", "https"), ("0", "None")])
def test_the_proxy_header_is_believed_only_when_a_proxy_is_declared(
    tmp_path: Path, declared: str, expected: str
) -> None:
    """Without a proxy in front, anybody could send X-Forwarded-Proto."""
    result = run_manage(
        "shell",
        "--no-imports",
        "-c",
        "from django.conf import settings; print(settings.SECURE_PROXY_SSL_HEADER)",
        data_dir=tmp_path,
        env={**GOOD_ENV, "PRITISK_BEHIND_PROXY": declared},
        settings_module=PROD,
    )
    assert expected in result.stdout
