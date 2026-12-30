"""Error codes owned by the readings app."""

from __future__ import annotations

from django.utils.translation import gettext_lazy as _

from pritisk.core.errors import register

IN_THE_FUTURE = register(
    "PRT-READ-0001", 422, _("A reading cannot be from the future.")
)
TOO_LONG_AGO = register(
    "PRT-READ-0002", 422, _("The date is too long ago to be right.")
)
DATE_AND_TIMESTAMP = register(
    "PRT-READ-0003", 422, _("Give either a date or an exact time, not both.")
)
DATE_NEEDS_PERIOD = register(
    "PRT-READ-0004", 422, _("A date needs a time of day: morning or evening.")
)
SYSTOLIC_OUT_OF_RANGE = register(
    "PRT-READ-0005", 422, _("Systolic pressure must be between 40 and 300.")
)
DIASTOLIC_OUT_OF_RANGE = register(
    "PRT-READ-0006", 422, _("Diastolic pressure must be between 20 and 200.")
)
PULSE_OUT_OF_RANGE = register(
    "PRT-READ-0007", 422, _("Pulse must be between 20 and 300.")
)
PRESSURES_SWAPPED = register(
    "PRT-READ-0008", 422, _("Systolic pressure must be higher than diastolic.")
)
