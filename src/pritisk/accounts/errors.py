"""Error codes owned by the accounts app."""

from __future__ import annotations

from django.utils.translation import gettext_lazy as _

from pritisk.core.errors import register

AUTHENTICATION_REQUIRED = register(
    "PRT-ACC-0001", 401, _("Sign in, or send an API token.")
)
INVALID_API_TOKEN = register(
    "PRT-ACC-0002", 401, _("The API token is unknown or has been revoked.")
)
CSRF_FAILED = register(
    "PRT-ACC-0003", 403, _("The page has expired. Reload it and try again.")
)
