from __future__ import annotations

from typing import Any

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class Period(models.TextChoices):
    """The half of the day a reading was taken in."""

    MORNING = "morning", _("Morning")
    EVENING = "evening", _("Evening")


class Reading(models.Model):
    """One blood pressure and pulse measurement.

    Every reading has a date and a label, in the user's time zone when the
    reading was entered; they do not move if the user later does. It also
    has a time, which services.py assumes if nobody gave it. Only readings
    from before it did so can lack one.

    Several readings may share a date and label. Rules about what makes a
    reading valid live in services.py, where the API, the import and the
    web page all go through them.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="readings",
        verbose_name=_("user"),
    )
    date = models.DateField(_("date"))
    period = models.CharField(_("time of day"), max_length=7, choices=Period.choices)
    measured_at = models.DateTimeField(_("measured at"), null=True, blank=True)
    systolic = models.PositiveSmallIntegerField(_("systolic"))
    diastolic = models.PositiveSmallIntegerField(_("diastolic"))
    pulse = models.PositiveSmallIntegerField(_("pulse"))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("reading")
        verbose_name_plural = _("readings")
        # "morning" sorts after "evening", hence the minus. Within one of
        # them, readings without a time come first.
        ordering = ("date", "-period", "measured_at", "pk")
        indexes = (models.Index(fields=("user", "date"), name="reading_user_date"),)
        constraints = (
            models.CheckConstraint(
                condition=models.Q(period__in=Period.values),
                name="reading_period_valid",
            ),
        )

    def __str__(self) -> str:
        return f"{self.date} {self.period} {self.systolic}/{self.diastolic}"

    @property
    def values(self) -> tuple[int, int, int]:
        """The three numbers, for comparing one reading with another."""
        return (self.systolic, self.diastolic, self.pulse)

    def as_dict(self) -> dict[str, Any]:
        """Describe the reading in the terms the API and exports use."""
        return {
            "date": self.date,
            "period": self.period,
            "measured_at": self.measured_at
            and self.measured_at.astimezone(self.user.zone),
            "systolic": self.systolic,
            "diastolic": self.diastolic,
            "pulse": self.pulse,
        }
