from pathlib import Path

import pytest
from django.core.exceptions import ImproperlyConfigured

from pritisk.settings import env


def test_env_str_returns_value(monkeypatch: pytest.MonkeyPatch) -> None:
    """Env str returns value."""
    monkeypatch.setenv("PRITISK_TEST_STR", "hello")
    assert env.env_str("PRITISK_TEST_STR") == "hello"


def test_env_str_returns_default_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    """Env str returns default when unset."""
    monkeypatch.delenv("PRITISK_TEST_STR", raising=False)
    assert env.env_str("PRITISK_TEST_STR", "fallback") == "fallback"


def test_env_str_raises_when_required_and_unset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Env str raises when required and unset."""
    monkeypatch.delenv("PRITISK_TEST_STR", raising=False)
    with pytest.raises(ImproperlyConfigured) as excinfo:
        env.env_str("PRITISK_TEST_STR")
    assert "PRITISK_TEST_STR" in str(excinfo.value)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1", True),
        ("true", True),
        ("YES", True),
        ("on", True),
        ("0", False),
        ("false", False),
        ("No", False),
        ("off", False),
    ],
)
def test_env_bool_parses_common_spellings(
    monkeypatch: pytest.MonkeyPatch, raw: str, expected: bool
) -> None:
    """Env bool parses common spellings."""
    monkeypatch.setenv("PRITISK_TEST_BOOL", raw)
    assert env.env_bool("PRITISK_TEST_BOOL") is expected


def test_env_bool_rejects_nonsense(monkeypatch: pytest.MonkeyPatch) -> None:
    """Env bool rejects nonsense."""
    monkeypatch.setenv("PRITISK_TEST_BOOL", "maybe")
    with pytest.raises(ImproperlyConfigured):
        env.env_bool("PRITISK_TEST_BOOL")


def test_env_int_parses_and_rejects(monkeypatch: pytest.MonkeyPatch) -> None:
    """Env int parses and rejects."""
    monkeypatch.setenv("PRITISK_TEST_INT", "42")
    assert env.env_int("PRITISK_TEST_INT") == 42
    monkeypatch.setenv("PRITISK_TEST_INT", "forty-two")
    with pytest.raises(ImproperlyConfigured):
        env.env_int("PRITISK_TEST_INT")


def test_env_list_splits_and_strips(monkeypatch: pytest.MonkeyPatch) -> None:
    """Env list splits and strips."""
    monkeypatch.setenv("PRITISK_TEST_LIST", "a, b ,c")
    assert env.env_list("PRITISK_TEST_LIST") == ["a", "b", "c"]


def test_env_list_returns_empty_for_blank(monkeypatch: pytest.MonkeyPatch) -> None:
    """Env list returns empty for blank."""
    monkeypatch.setenv("PRITISK_TEST_LIST", "  ")
    assert env.env_list("PRITISK_TEST_LIST") == []


def test_load_dotenv_sets_only_missing_keys(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Load dotenv sets only missing keys."""
    dotenv = tmp_path / ".env"
    dotenv.write_text(
        "# a comment\n"
        "PRITISK_FROM_FILE=file-value\n"
        "PRITISK_ALREADY_SET=file-value\n"
        "\n"
        'PRITISK_QUOTED="quoted value"\n',
        encoding="utf-8",
    )
    monkeypatch.delenv("PRITISK_FROM_FILE", raising=False)
    monkeypatch.setenv("PRITISK_ALREADY_SET", "real-value")
    monkeypatch.delenv("PRITISK_QUOTED", raising=False)

    env.load_dotenv(dotenv)

    assert env.env_str("PRITISK_FROM_FILE") == "file-value"
    assert env.env_str("PRITISK_ALREADY_SET") == "real-value"
    assert env.env_str("PRITISK_QUOTED") == "quoted value"


def test_load_dotenv_is_silent_when_absent(tmp_path: Path) -> None:
    """Load dotenv is silent when absent."""
    env.load_dotenv(tmp_path / "nope.env")
