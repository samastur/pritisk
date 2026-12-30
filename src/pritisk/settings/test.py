"""Settings for the test suite: fast, deterministic, offline."""

from pathlib import Path

from pritisk.settings.base import *  # noqa: F403

SECRET_KEY = "test-insecure-not-a-real-secret"  # noqa: S105
ALLOWED_HOSTS = ["testserver"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    },
}

# Hashing passwords slowly is the point in production and a waste here.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# Tests that need these point them at a folder of their own.
PRITISK_RELEASES_FILE = Path("/nonexistent/pritisk-tests/releases.json")
PRITISK_BACKUP_PATH = Path("/nonexistent/pritisk-tests/backups")
