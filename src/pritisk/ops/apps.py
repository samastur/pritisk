from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class OpsConfig(AppConfig):
    """What whoever runs the site needs, all of it on the command line."""

    name = "pritisk.ops"
    verbose_name = _("Operations")
