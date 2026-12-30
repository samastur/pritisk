from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class AccountsConfig(AppConfig):
    """Who may use the app, and how they prove it."""

    name = "pritisk.accounts"
    verbose_name = _("Accounts")
