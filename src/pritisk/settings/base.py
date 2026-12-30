"""Settings shared by every environment."""

from __future__ import annotations

from pathlib import Path

from django.utils.csp import CSP

from pritisk.settings.env import env_int, env_str, load_dotenv

BASE_DIR = Path(__file__).resolve().parents[3]

load_dotenv(BASE_DIR / ".env")

# Each environment module sets its own SECRET_KEY, DEBUG and
# ALLOWED_HOSTS. Production takes them from the environment and refuses
# to start without them.
SECRET_KEY = ""
DEBUG = False
ALLOWED_HOSTS: list[str] = []

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "ninja",
    "pritisk.core",
    "pritisk.accounts",
    "pritisk.readings",
    "pritisk.ops",
]

MIDDLEWARE = [
    "pritisk.core.middleware.HealthCheckMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# Every script and stylesheet is a file of ours, so nothing else may run.
SECURE_CSP = {
    "default-src": [CSP.SELF],
    "img-src": [CSP.SELF, "data:"],
    "object-src": [CSP.NONE],
    "base-uri": [CSP.NONE],
    "form-action": [CSP.SELF],
    "frame-ancestors": [CSP.NONE],
}
X_FRAME_OPTIONS = "DENY"

ROOT_URLCONF = "pritisk.urls"
WSGI_APPLICATION = "pritisk.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

_DB_PATH = Path(env_str("PRITISK_DB_PATH", str(BASE_DIR / "db.sqlite3")))
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(_DB_PATH),
        "OPTIONS": {
            # WAL lets readers proceed while a write is in flight, and
            # IMMEDIATE takes the write lock up front instead of failing
            # partway through. The right shape for one small writer.
            "init_command": "PRAGMA journal_mode=WAL;",
            "transaction_mode": "IMMEDIATE",
        },
    },
}

# Release bookkeeping for deploys and rollbacks. The history and the
# snapshots sit beside the database, so one folder holds everything.
PRITISK_RELEASE = env_str("PRITISK_RELEASE", "dev")
PRITISK_RELEASES_FILE = _DB_PATH.parent / "releases.json"
PRITISK_BACKUP_PATH = Path(
    env_str("PRITISK_BACKUP_PATH", str(_DB_PATH.parent / "backups"))
)
PRITISK_BACKUP_KEEP = env_int("PRITISK_BACKUP_KEEP", 10)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = [
    "pritisk.accounts.backends.LoginCodeBackend",
    # Passwords, which only staff have.
    "django.contrib.auth.backends.ModelBackend",
]
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "login"

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation."
        "UserAttributeSimilarityValidator"
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# A login code is long and nobody types it for fun, so a browser stays
# signed in for half a year. Replacing the code signs it out at once.
SESSION_COOKIE_AGE = env_int("PRITISK_SESSION_DAYS", 180) * 24 * 60 * 60

LANGUAGE_CODE = "en-gb"
# Stored times are UTC. Each user has a time zone of their own, which
# decides which day and which half of it a reading belongs to.
TIME_ZONE = "UTC"
PRITISK_DEFAULT_TIME_ZONE = env_str("PRITISK_DEFAULT_TIME_ZONE", "Europe/Ljubljana")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
# Filled by collectstatic when the image is built.
STATIC_ROOT = BASE_DIR / "staticfiles"

# Django's own default sends production errors to mail_admins only, and
# this app sends no mail. Everything goes to the console instead, where
# Docker or systemd keeps it.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "plain": {"format": "{asctime} {levelname} {name}: {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "plain"},
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}
