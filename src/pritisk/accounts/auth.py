"""How the API finds out who is calling.

Order matters where these are used. django-ninja stops at the first
authenticator that raises, and its SessionAuth raises on any unsafe request
without a CSRF token, before it looks at anything else. Listed first, it
would reject every POST that carries a perfectly good API token. So the API
declares ``auth=[ApiTokenAuth(), SessionAuth()]``.
"""

from __future__ import annotations

from typing import Any

from django.http import HttpRequest
from ninja.errors import HttpError
from ninja.security import HttpBearer
from ninja.security import SessionAuth as NinjaSessionAuth

from pritisk.accounts.errors import CSRF_FAILED, INVALID_API_TOKEN
from pritisk.accounts.models import ApiToken, User
from pritisk.core.errors import PritiskError


def current_user(request: HttpRequest) -> User:
    """Return the user, whom login_required or the API has vouched for."""
    if not isinstance(request.user, User):
        raise TypeError("This needs a signed-in user.")
    return request.user


class ApiTokenAuth(HttpBearer):
    """Accept ``Authorization: Bearer pritisk_...``."""

    def authenticate(self, request: HttpRequest, token: str) -> User:
        """Return the token's owner, or say that the token is no good.

        Falling through to the session instead would tell a client with a
        revoked token that it had sent none.
        """
        found = (
            ApiToken.objects.select_related("user")
            .filter(token_hash=ApiToken.hash_token(token), user__is_active=True)
            .first()
        )
        if found is None:
            raise PritiskError(INVALID_API_TOKEN)
        found.touch()
        request.user = found.user
        return found.user


class SessionAuth(NinjaSessionAuth):
    """Ninja's session authentication, reporting errors the way we do."""

    def _get_key(self, request: HttpRequest) -> Any:  # noqa: ANN401
        """Read the session cookie, which includes the CSRF check."""
        try:
            return super()._get_key(request)
        except HttpError as exc:
            raise PritiskError(CSRF_FAILED) from exc
