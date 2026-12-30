"""The API, and the one place where failures become responses."""

from __future__ import annotations

import logging
from typing import Any

from django.http import Http404, HttpRequest, HttpResponse
from ninja import NinjaAPI
from ninja.errors import AuthenticationError, HttpError, ValidationError

from pritisk.accounts.auth import ApiTokenAuth, SessionAuth
from pritisk.accounts.errors import AUTHENTICATION_REQUIRED
from pritisk.core.errors import (
    INTERNAL_ERROR,
    MALFORMED_REQUEST,
    NOT_FOUND,
    VALIDATION_ERROR,
    ErrorCode,
    PritiskError,
)
from pritisk.readings.api import router as readings_router

logger = logging.getLogger(__name__)

api = NinjaAPI(
    title="Pritisk API",
    version="1.0.0",
    # Ninja's documentation page needs inline scripts, which the content
    # security policy forbids. See docs/api.md and docs/openapi.json.
    docs_url=None,
    openapi_url=None,
    # Token first; pritisk/accounts/auth.py says why.
    auth=[ApiTokenAuth(), SessionAuth()],
)
api.add_router("/", readings_router)


def _respond(
    request: HttpRequest, error: ErrorCode, details: dict[str, Any] | None = None
) -> HttpResponse:
    """Wrap an error in the one shape clients have to know."""
    return api.create_response(
        request,
        {
            "error": {
                "code": error.code,
                "message": str(error.message),
                "details": details or {},
            }
        },
        status=error.http_status,
    )


@api.exception_handler(PritiskError)
def _known(request: HttpRequest, exc: PritiskError) -> HttpResponse:
    """Report a failure that has a code of its own."""
    return _respond(request, exc.error_code, exc.details)


@api.exception_handler(ValidationError)
def _invalid(request: HttpRequest, exc: ValidationError) -> HttpResponse:
    """Report fields that are missing, misspelt or of the wrong type."""
    fields = [
        {"field": str(error["loc"][-1]), "message": error["msg"]}
        for error in exc.errors
    ]
    return _respond(request, VALIDATION_ERROR, {"fields": fields})


@api.exception_handler(HttpError)
def _malformed(request: HttpRequest, exc: HttpError) -> HttpResponse:
    """Report a body that could not even be parsed."""
    return _respond(request, MALFORMED_REQUEST)


@api.exception_handler(Http404)
def _missing(request: HttpRequest, exc: Http404) -> HttpResponse:
    """Report a reading that does not exist or belongs to somebody else."""
    return _respond(request, NOT_FOUND)


@api.exception_handler(AuthenticationError)
def _anonymous(request: HttpRequest, exc: AuthenticationError) -> HttpResponse:
    """Report a request with neither a token nor a session."""
    return _respond(request, AUTHENTICATION_REQUIRED)


@api.exception_handler(Exception)
def _unexpected(request: HttpRequest, exc: Exception) -> HttpResponse:
    """Log the details and keep them from the client."""
    logger.exception("Unhandled exception while serving %s", request.path)
    return _respond(request, INTERNAL_ERROR)
