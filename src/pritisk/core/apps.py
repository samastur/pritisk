from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class CoreConfig(AppConfig):
    """What every other app shares: errors, layout and the health check."""

    name = "pritisk.core"
    verbose_name = _("Core")
