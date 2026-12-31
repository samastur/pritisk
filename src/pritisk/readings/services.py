"""The rules every reading has to follow, however it gets here."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone

from pritisk.accounts.models import User
from pritisk.core.errors import ErrorCode, PritiskError
from pritisk.readings import errors
from pritisk.readings.models import Period, Reading

NOON = time(12)
# When a reading was taken if all that is known is the half of the day.
USUAL_TIMES = {Period.MORNING: time(8), Period.EVENING: time(20)}
# Nobody has readings from before the cuff was invented; a year such as
# 0026 is a typing mistake.
EARLIEST = date(1900, 1, 1)
# Clocks differ. A phone a little ahead of the server is not a prophet.
CLOCK_TOLERANCE = timedelta(minutes=2)

SYSTOLIC_RANGE = range(40, 301)
DIASTOLIC_RANGE = range(20, 201)
PULSE_RANGE = range(20, 301)


@dataclass(frozen=True, slots=True)
class Moment:
    """When a reading was taken, as exactly as is known."""

    date: date
    period: Period
    measured_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class Measurement:
    """The three numbers a monitor shows. Refuses impossible ones."""

    systolic: int
    diastolic: int
    pulse: int

    def __post_init__(self) -> None:
        checks: tuple[tuple[bool, ErrorCode], ...] = (
            (self.systolic in SYSTOLIC_RANGE, errors.SYSTOLIC_OUT_OF_RANGE),
            (self.diastolic in DIASTOLIC_RANGE, errors.DIASTOLIC_OUT_OF_RANGE),
            (self.pulse in PULSE_RANGE, errors.PULSE_OUT_OF_RANGE),
            (self.systolic > self.diastolic, errors.PRESSURES_SWAPPED),
        )
        for passed, error in checks:
            if not passed:
                raise PritiskError(error)


def _from_timestamp(
    zone: ZoneInfo, measured_at: datetime, period: Period | None, now: datetime
) -> Moment:
    """Work out the day and its half from an exact time."""
    if measured_at.date() < EARLIEST:
        raise PritiskError(errors.TOO_LONG_AGO)
    if timezone.is_naive(measured_at):
        measured_at = measured_at.replace(tzinfo=zone)
    if measured_at > now + CLOCK_TOLERANCE:
        raise PritiskError(errors.IN_THE_FUTURE)
    local = measured_at.astimezone(zone)
    if period is None:
        period = Period.MORNING if local.time() < NOON else Period.EVENING
    return Moment(
        local.date(), period, measured_at.astimezone(UTC).replace(microsecond=0)
    )


def _check_begun(zone: ZoneInfo, day: date, period: Period, now: datetime) -> None:
    """Refuse half a day that has not begun, or that is absurdly old."""
    if day < EARLIEST:
        raise PritiskError(errors.TOO_LONG_AGO)
    begins = NOON if period is Period.EVENING else time.min
    if datetime.combine(day, begins) > now.astimezone(zone).replace(tzinfo=None):
        raise PritiskError(errors.IN_THE_FUTURE)


def _from_date(zone: ZoneInfo, day: date, period: Period, now: datetime) -> Moment:
    """Assume the usual time of a day's half, once that half has begun.

    Before the usual time has come, the reading can only be from now.
    """
    _check_begun(zone, day, period, now)
    usual = datetime.combine(day, USUAL_TIMES[period], zone)
    # Compared in UTC: within one zone Python ignores the offsets.
    return Moment(day, period, min(usual.astimezone(UTC), now).replace(microsecond=0))


def resolve_moment(
    zone: ZoneInfo,
    *,
    day: date | None = None,
    period: Period | None = None,
    measured_at: datetime | None = None,
) -> Moment:
    """Turn what somebody said about the time into a Moment.

    There are three ways to say it: a date with a label, an exact time, or
    nothing at all, which means now. Before noon in *zone* is morning and
    the rest is evening, unless a label says otherwise. A time without an
    offset is a time in *zone*, and a date with a label is taken to mean
    eight o'clock. The future is refused.
    """
    now = timezone.now()
    if day is None:
        return _from_timestamp(zone, measured_at or now, period, now)
    if measured_at is not None:
        raise PritiskError(errors.DATE_AND_TIMESTAMP)
    if period is None:
        raise PritiskError(errors.DATE_NEEDS_PERIOD)
    return _from_date(zone, day, period, now)


def resolve_change(
    reading: Reading,
    zone: ZoneInfo,
    *,
    day: date | None = None,
    period: Period | None = None,
    measured_at: datetime | None = None,
) -> Moment:
    """Work out when a corrected reading was taken.

    Saying nothing about the time leaves it alone, and a label on its own
    changes only the label. An old reading without a time gets one only
    along with a new date.
    """
    if day is not None or measured_at is not None:
        return resolve_moment(zone, day=day, period=period, measured_at=measured_at)
    period = period or Period(reading.period)
    if reading.measured_at is None:
        _check_begun(zone, reading.date, period, timezone.now())
        return Moment(reading.date, period)
    return Moment(reading.date, period, reading.measured_at)


def _assign(reading: Reading, moment: Moment, measurement: Measurement) -> None:
    """Copy a moment and its numbers onto a reading."""
    reading.date = moment.date
    reading.period = moment.period
    reading.measured_at = moment.measured_at
    reading.systolic = measurement.systolic
    reading.diastolic = measurement.diastolic
    reading.pulse = measurement.pulse


@transaction.atomic
def add_reading(
    user: User, moment: Moment, measurement: Measurement
) -> tuple[Reading, bool]:
    """Store a reading and say whether it is new.

    A client that lost the answer to its first attempt will send the same
    reading again. The same numbers at the same second are that, so the
    stored reading is returned. That includes a time that was assumed:
    nothing could tell two such readings apart.
    """
    reading = Reading(user=user)
    _assign(reading, moment, measurement)
    if moment.measured_at is not None:
        for twin in Reading.objects.filter(user=user, measured_at=moment.measured_at):
            if twin.values == reading.values and twin.period == reading.period:
                return twin, False
    reading.save()
    return reading, True


def change_reading(reading: Reading, moment: Moment, measurement: Measurement) -> None:
    """Replace everything a reading says."""
    _assign(reading, moment, measurement)
    reading.save()
