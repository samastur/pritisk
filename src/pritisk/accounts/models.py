from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta
from typing import Any, ClassVar
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from pritisk.accounts.codes import hash_code, new_code
from pritisk.accounts.managers import UserManager
from pritisk.accounts.validators import validate_time_zone


def default_time_zone() -> str:
    """Return the time zone that new accounts start with."""
    return settings.PRITISK_DEFAULT_TIME_ZONE


class User(AbstractBaseUser, PermissionsMixin):
    """Somebody who keeps readings here, or runs the place.

    Ordinary users sign in with a login code and have no password. Staff
    sign in with a password and have no code, so that a code found on a
    phone can never open the admin.
    """

    username = models.CharField(
        _("name"),
        max_length=150,
        unique=True,
        error_messages={"unique": _("Somebody already has that name.")},
    )
    time_zone = models.CharField(
        _("time zone"),
        max_length=64,
        default=default_time_zone,
        validators=[validate_time_zone],
        help_text=_("Decides which day, and which half of it, a reading belongs to."),
    )
    # NULL, not an empty string: the column is unique and many accounts
    # may be without a code.
    login_code_hash = models.CharField(  # noqa: DJ001
        max_length=64, unique=True, null=True, editable=False
    )
    login_code_created_at = models.DateTimeField(
        _("login code issued at"), null=True, editable=False
    )
    is_active = models.BooleanField(_("active"), default=True)
    is_staff = models.BooleanField(
        _("staff"),
        default=False,
        help_text=_("Can open the admin. Staff sign in with a password, not a code."),
    )
    date_joined = models.DateTimeField(_("date joined"), default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    class Meta:
        verbose_name = _("user")
        verbose_name_plural = _("users")
        ordering = ("username",)

    def __str__(self) -> str:
        return self.username

    def save(self, **kwargs: Any) -> None:
        """Drop the login code of an account that becomes staff."""
        if self.is_staff and self.login_code_hash is not None:
            self.login_code_hash = None
            self.login_code_created_at = None
            if (fields := kwargs.get("update_fields")) is not None:
                kwargs["update_fields"] = {
                    *fields,
                    "login_code_hash",
                    "login_code_created_at",
                }
        super().save(**kwargs)

    @property
    def zone(self) -> ZoneInfo:
        """The user's time zone, ready for use."""
        return ZoneInfo(self.time_zone)

    def issue_login_code(self) -> str:
        """Replace the login code and return the new one, for the only time.

        Everything signed in with the old code is signed out. Sessions are
        tied to the password hash, and an unusable password is random, so
        setting a fresh one ends them.
        """
        if self.is_staff:
            raise ValueError("Staff sign in with a password, not a code.")
        raw = new_code()
        self.login_code_hash = hash_code(raw)
        self.login_code_created_at = timezone.now()
        self.set_unusable_password()
        self.save()
        return raw


class ApiToken(models.Model):
    """A credential for one client of the API.

    Only the hash is stored. The token itself is shown once, when it is
    made. Revoking a token deletes it.
    """

    # Not a secret: a marker by which secret scanners can recognise the
    # tokens that follow it, and by which nobody mistakes one for a code.
    PREFIX = "pritisk_"
    # Noting every use would turn each read into a write.
    TOUCH_INTERVAL = timedelta(minutes=1)

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="api_tokens",
        verbose_name=_("user"),
    )
    name = models.CharField(_("name"), max_length=50)
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    last_used_at = models.DateTimeField(_("last used at"), null=True, editable=False)

    class Meta:
        verbose_name = _("API token")
        verbose_name_plural = _("API tokens")
        ordering = ("-created_at", "-pk")

    def __str__(self) -> str:
        return f"{self.name} ({self.user})"

    @staticmethod
    def hash_token(raw: str) -> str:
        """Return the form in which a token is stored and looked up."""
        return hashlib.sha256(raw.encode()).hexdigest()

    @classmethod
    def issue(cls, user: User, name: str) -> tuple[ApiToken, str]:
        """Create a token; the raw value returned is never available again."""
        raw = f"{cls.PREFIX}{secrets.token_urlsafe(32)}"
        token = cls.objects.create(user=user, name=name, token_hash=cls.hash_token(raw))
        return token, raw

    def touch(self) -> None:
        """Remember that the token was used, to the nearest minute."""
        now = timezone.now()
        if self.last_used_at is None or now - self.last_used_at >= self.TOUCH_INTERVAL:
            self.last_used_at = now
            self.save(update_fields=["last_used_at"])
