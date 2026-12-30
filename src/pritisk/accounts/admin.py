from __future__ import annotations

from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group
from django.db.models import QuerySet
from django.forms import ModelForm
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _

from pritisk.accounts.forms import UserChangeForm, UserCreationForm
from pritisk.accounts.models import ApiToken, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Creates accounts and hands out their login codes.

    Readings are deliberately nowhere in the admin: running the server is
    no reason to browse other people's health data.
    """

    form = UserChangeForm
    add_form = UserCreationForm
    list_display = (
        "username",
        "is_active",
        "is_staff",
        "login_code_created_at",
        "last_login",
    )
    list_filter = ("is_active", "is_staff")
    search_fields = ("username",)
    ordering = ("username",)
    filter_horizontal = ()
    actions = ("issue_login_code",)
    readonly_fields = ("login_code_created_at", "last_login", "date_joined")
    fieldsets = (
        (None, {"fields": ("username", "password", "time_zone")}),
        (_("Access"), {"fields": ("is_active", "is_staff", "is_superuser")}),
        (
            _("Dates"),
            {"fields": ("login_code_created_at", "last_login", "date_joined")},
        ),
    )
    add_fieldsets = (
        (
            None,
            {
                "description": _(
                    "The login code is shown once, after you save. To add an "
                    "administrator, save first, then tick staff status and set a "
                    "password."
                ),
                "fields": ("username", "time_zone"),
            },
        ),
    )

    def save_model(
        self, request: HttpRequest, obj: User, form: ModelForm[User], change: bool
    ) -> None:
        """Give a new account its first login code."""
        super().save_model(request, obj, form, change)
        if not change:
            self._show_new_code(request, obj)

    @admin.action(description=_("Issue a new login code (the old one stops working)"))
    def issue_login_code(self, request: HttpRequest, queryset: QuerySet[User]) -> None:
        """Replace lost codes, and sign out whoever used the old ones."""
        for user in queryset:
            if user.is_staff:
                self.message_user(
                    request,
                    _("%(name)s is staff and signs in with a password.")
                    % {"name": user},
                    messages.WARNING,
                )
            else:
                self._show_new_code(request, user)

    def _show_new_code(self, request: HttpRequest, user: User) -> None:
        """Issue a code and show it, which is possible only now."""
        self.message_user(
            request,
            _(
                "Login code for %(name)s: %(code)s. Copy it now; it will not be "
                "shown again."
            )
            % {"name": user, "code": user.issue_login_code()},
            messages.WARNING,
        )


@admin.register(ApiToken)
class ApiTokenAdmin(admin.ModelAdmin):
    """Lets an administrator see and revoke tokens, but not make them."""

    list_display = ("name", "user", "created_at", "last_used_at")
    list_filter = ("user",)

    def has_add_permission(self, request: HttpRequest) -> bool:
        """Tokens are made by the people they belong to."""
        return False

    def has_change_permission(
        self, request: HttpRequest, obj: ApiToken | None = None
    ) -> bool:
        """There is nothing about a token to change."""
        return False


# Permissions here are all or nothing, so groups would only confuse.
admin.site.unregister(Group)
