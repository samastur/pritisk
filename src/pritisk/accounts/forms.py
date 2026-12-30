from __future__ import annotations

from typing import Any
from zoneinfo import available_timezones

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserChangeForm as BaseUserChangeForm
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _

from pritisk.accounts.models import ApiToken, User


class LoginCodeForm(forms.Form):
    """The login page's only question. Fits Django's LoginView."""

    login_code = forms.CharField(
        label=_("Login code"),
        max_length=100,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "current-password", "autofocus": True}
        ),
    )

    def __init__(
        self, request: HttpRequest | None = None, *args: Any, **kwargs: Any
    ) -> None:
        self.request = request
        self.user: User | None = None
        super().__init__(*args, **kwargs)

    def clean_login_code(self) -> str:
        """Reject a code that opens no account, without saying why."""
        code = self.cleaned_data["login_code"]
        user = authenticate(self.request, login_code=code)
        self.user = user if isinstance(user, User) else None
        if self.user is None:
            raise forms.ValidationError(_("That code does not work. Check it."))
        return code

    def get_user(self) -> User | None:
        """Return the account the code opened, as LoginView expects."""
        return self.user


class TimeZoneField(forms.ChoiceField):
    """A choice of every place in the time zone database."""

    def __init__(self, **kwargs: Any) -> None:
        names = sorted(name for name in available_timezones() if "/" in name)
        choices = [("UTC", "UTC"), *((name, name) for name in names)]
        super().__init__(choices=choices, **kwargs)


class TimeZoneForm(forms.ModelForm):
    """Lets users say where they are."""

    time_zone = TimeZoneField(label=_("Time zone"))

    class Meta:
        model = User
        fields = ("time_zone",)


class ApiTokenForm(forms.ModelForm):
    """Asks what a new token is for."""

    class Meta:
        model = ApiToken
        fields = ("name",)
        labels = {"name": _("What will use it?")}  # noqa: RUF012


class UserCreationForm(forms.ModelForm):
    """The admin's form for a new account, which needs only a name."""

    class Meta:
        model = User
        fields = ("username", "time_zone")


class UserChangeForm(BaseUserChangeForm):
    """Django's form, pointed at our user model."""

    class Meta(BaseUserChangeForm.Meta):
        model = User
