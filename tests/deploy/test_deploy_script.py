"""deploy.sh, run for real against a docker command that only takes notes."""

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest
from django.conf import settings

SCRIPT = Path(settings.BASE_DIR) / "deploy" / "deploy.sh"

# Writes down the tag in .env and its own arguments, then answers as told
# through the environment.
DOCKER = """#!/bin/sh
echo "$(sed -n 's/^PRITISK_TAG=//p' .env) $*" >>calls
case "$*" in
    *release_plan*) echo "$FAKE_PLAN" ;;
    *"releases --current"*) echo "$FAKE_CURRENT" ;;
    *"rollback_to"*) [ -z "$FAKE_ROLLBACK_FAILS" ] ;;
    *" up "*) [ "$(sed -n 's/^PRITISK_TAG=//p' .env)" != "$FAKE_BROKEN" ] ;;
esac
"""

Run = Callable[..., subprocess.CompletedProcess[str]]


@pytest.fixture
def host(tmp_path: Path) -> Path:
    """A folder on the server where v1.0.0 runs."""
    commands = tmp_path / "bin"
    commands.mkdir()
    # flock is missing on macOS, and the lock is not what is tested.
    for name, script in (("docker", DOCKER), ("flock", "#!/bin/sh\n")):
        (commands / name).write_text(script, "utf-8")
        (commands / name).chmod(0o755)
    (tmp_path / "compose.yaml").touch()
    (tmp_path / ".env").write_text("PRITISK_TAG=v1.0.0\nPRITISK_PORT=8001\n", "utf-8")
    return tmp_path


@pytest.fixture
def deploy(host: Path) -> Run:
    """Run the script with some arguments and answers for docker."""

    def run(*args: str, **answers: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603  (our own script)
            [str(SCRIPT), *args],
            env={
                "PATH": f"{host / 'bin'}:{os.environ['PATH']}",
                "PRITISK_DIR": str(host),
                **answers,
            },
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )

    return run


def _env(host: Path) -> str:
    """Read what compose would."""
    return (host / ".env").read_text("utf-8")


def _calls(host: Path) -> list[str]:
    """List the docker calls, shortened, each after the tag in force."""
    path = host / "calls"
    if not path.exists():
        return []
    noise = ("compose run --rm --no-deps -T app manage.py ", "compose ")
    lines = path.read_text("utf-8").splitlines()
    for text in noise:
        lines = [line.replace(text, "") for line in lines]
    return lines


def test_a_new_release_is_pulled_and_started(host: Path, deploy: Run) -> None:
    """The rest of .env stays as it was."""
    result = deploy("v1.1.0", FAKE_PLAN="forward")
    assert result.returncode == 0, result.stderr
    assert _env(host) == "PRITISK_PORT=8001\nPRITISK_TAG=v1.1.0\n"
    assert _calls(host) == [
        "v1.0.0 pull ghcr.io/samastur/pritisk:v1.1.0",
        "v1.0.0 release_plan v1.1.0",
        "v1.1.0 up -d --wait --wait-timeout 90 app",
    ]


def test_the_first_release_needs_no_plan(host: Path, deploy: Run) -> None:
    """There is nothing yet to compare it with."""
    (host / ".env").write_text("PRITISK_TAG=\n", "utf-8")
    assert deploy("v1.0.0").returncode == 0
    assert not any("release_plan" in call for call in _calls(host))
    assert _env(host) == "PRITISK_TAG=v1.0.0\n"


def test_a_release_that_does_not_start_is_undone(host: Path, deploy: Run) -> None:
    """Its database snapshot comes back, and so does the old release."""
    result = deploy("v1.1.0", FAKE_PLAN="forward", FAKE_BROKEN="v1.1.0")
    assert result.returncode == 1
    assert "Returned to v1.0.0." in result.stderr
    assert "PRITISK_TAG=v1.0.0" in _env(host)
    *_, stop, restore, start = _calls(host)
    assert stop == "v1.1.0 stop app"
    assert restore.startswith("v1.0.0 restore --earliest-since 20")
    assert start.startswith("v1.0.0 up ")


def test_a_rollback_migrates_down_with_the_newer_release(
    host: Path, deploy: Run
) -> None:
    """Only that one knows how. The switch comes afterwards."""
    result = deploy("v0.9.0", FAKE_PLAN="rollback")
    assert result.returncode == 0, result.stderr
    assert _calls(host)[2:] == [
        "v1.0.0 stop app",
        "v1.0.0 rollback_to v0.9.0",
        "v0.9.0 up -d --wait --wait-timeout 90 app",
    ]


def test_a_failed_rollback_keeps_the_current_release(host: Path, deploy: Run) -> None:
    """Started again, with nothing switched."""
    result = deploy("v0.9.0", FAKE_PLAN="rollback", FAKE_ROLLBACK_FAILS="yes")
    assert result.returncode == 1
    assert "PRITISK_TAG=v1.0.0" in _env(host)
    assert _calls(host)[-1].startswith("v1.0.0 up ")


def test_restoring_a_snapshot_starts_its_release(host: Path, deploy: Run) -> None:
    """The snapshot knows which one that is."""
    result = deploy("restore", "a-snapshot.sqlite3", FAKE_CURRENT="v0.9.0")
    assert result.returncode == 0, result.stderr
    assert "v1.0.0 restore a-snapshot.sqlite3" in _calls(host)
    assert _calls(host)[-1].startswith("v0.9.0 up ")


@pytest.mark.parametrize(
    "request_", ["", "status", "v1.0", "latest", "v1.0.0; rm -rf /", "v1.0.0 v1.0.1"]
)
def test_the_key_for_github_can_only_name_a_release(
    host: Path, deploy: Run, request_: str
) -> None:
    """Whoever steals it gets no further than that."""
    result = deploy("--ssh", SSH_ORIGINAL_COMMAND=request_)
    assert result.returncode == 1
    assert "Refused" in result.stderr
    assert _calls(host) == []


def test_github_deploys_through_ssh(host: Path, deploy: Run) -> None:
    """The tag arrives as the command SSH was asked to run."""
    result = deploy("--ssh", SSH_ORIGINAL_COMMAND="v1.1.0", FAKE_PLAN="forward")
    assert result.returncode == 0, result.stderr
    assert "PRITISK_TAG=v1.1.0" in _env(host)
