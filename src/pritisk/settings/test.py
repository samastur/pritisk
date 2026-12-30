"""Settings for the test suite: fast, deterministic, offline."""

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
