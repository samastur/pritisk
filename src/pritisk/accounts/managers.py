from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django.contrib.auth.base_user import BaseUserManager

if TYPE_CHECKING:
    from pritisk.accounts.models import User


class UserManager(BaseUserManager["User"]):
    """Creates accounts that have a name and, for staff only, a password."""

    use_in_migrations = True

    def create_user(
        self, username: str, password: str | None = None, **extra: Any
    ) -> User:
        """Create an account; it cannot sign in until it is given a code."""
        if not username:
            raise ValueError("A username is required.")
        user = self.model(username=username, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(
        self, username: str, password: str | None = None, **extra: Any
    ) -> User:
        """Create an administrator, who signs in with a password."""
        return self.create_user(
            username, password, **{**extra, "is_staff": True, "is_superuser": True}
        )
