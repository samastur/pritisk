"""Signing in with a login code."""

from __future__ import annotations

from typing import Any

from django.contrib.auth.backends import BaseBackend
from django.http import HttpRequest

from pritisk.accounts.codes import hash_code
from pritisk.accounts.models import User


class LoginCodeBackend(BaseBackend):
    """Find the account a code belongs to.

    Staff are refused even if a code of theirs were to exist.
    """

    def authenticate(
        self, request: HttpRequest | None, login_code: str = "", **credentials: Any
    ) -> User | None:
        """Return the active account with this code, if there is one."""
        if not login_code:
            return None
        return User.objects.filter(
            login_code_hash=hash_code(login_code), is_active=True, is_staff=False
        ).first()

    def get_user(self, user_id: int) -> User | None:
        """Load the account of a session that a code opened."""
        return User.objects.filter(pk=user_id, is_active=True, is_staff=False).first()
