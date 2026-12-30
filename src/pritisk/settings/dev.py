"""Local development settings."""

from pritisk.settings.base import *  # noqa: F403

DEBUG = True
SECRET_KEY = "dev-insecure-not-a-real-secret"  # noqa: S105
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
