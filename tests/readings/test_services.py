from datetime import UTC, date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from pritisk.accounts.models import User
from pritisk.core.errors import ErrorCode, PritiskError
from pritisk.readings import errors
from pritisk.readings.models import Period, Reading
from pritisk.readings.services import (
    Measurement,
    Moment,
    add_reading,
    change_reading,
    resolve_change,
    resolve_moment,
)

LJUBLJANA = ZoneInfo("Europe/Ljubljana")
NUMBERS = Measurement(121, 79, 61)


def _refusal(error: ErrorCode) -> pytest.RaisesExc[PritiskError]:
    """Expect a particular error code."""
    return pytest.RaisesExc(PritiskError, match=f"^{error.code}$")


@pytest.mark.parametrize(
    ("numbers", "error"),
    [
        ((39, 30, 60), errors.SYSTOLIC_OUT_OF_RANGE),
        ((301, 80, 60), errors.SYSTOLIC_OUT_OF_RANGE),
        ((120, 19, 60), errors.DIASTOLIC_OUT_OF_RANGE),
        ((250, 201, 60), errors.DIASTOLIC_OUT_OF_RANGE),
        ((120, 80, 19), errors.PULSE_OUT_OF_RANGE),
        ((120, 80, 301), errors.PULSE_OUT_OF_RANGE),
        ((80, 120, 60), errors.PRESSURES_SWAPPED),
        ((90, 90, 60), errors.PRESSURES_SWAPPED),
    ],
)
def test_impossible_numbers_are_refused(
    numbers: tuple[int, int, int], error: ErrorCode
) -> None:
    """Each number has its limits and systolic is the higher one."""
    with _refusal(error):
        Measurement(*numbers)


@pytest.mark.parametrize("numbers", [(40, 20, 20), (300, 200, 300)])
def test_the_limits_themselves_are_allowed(numbers: tuple[int, int, int]) -> None:
    """Extreme but possible numbers pass."""
    assert Measurement(*numbers).systolic == numbers[0]


@pytest.mark.usefixtures("now")
@pytest.mark.parametrize(
    ("clock", "period"),
    [
        ("00:00", Period.MORNING),
        ("11:59:59", Period.MORNING),
        ("12:00", Period.EVENING),
        ("23:59", Period.EVENING),
    ],
)
def test_noon_divides_the_day(clock: str, period: Period) -> None:
    """Before noon is morning, from noon on is evening."""
    moment = resolve_moment(
        LJUBLJANA, measured_at=datetime.fromisoformat(f"2027-01-04T{clock}")
    )
    assert (moment.date, moment.period) == (date(2027, 1, 4), period)


@pytest.mark.usefixtures("now")
def test_the_day_is_the_users_day() -> None:
    """Late evening in UTC is already the next morning in Ljubljana."""
    moment = resolve_moment(
        LJUBLJANA, measured_at=datetime(2027, 1, 3, 23, 30, tzinfo=UTC)
    )
    assert (moment.date, moment.period) == (date(2027, 1, 4), Period.MORNING)


@pytest.mark.usefixtures("now")
def test_a_time_without_an_offset_is_local() -> None:
    """Summer time is taken into account."""
    moment = resolve_moment(LJUBLJANA, measured_at=datetime(2026, 7, 1, 8, 0))
    assert moment.measured_at == datetime(2026, 7, 1, 6, 0, tzinfo=UTC)


def test_saying_nothing_means_now(now: datetime) -> None:
    """The server's clock is used."""
    assert resolve_moment(LJUBLJANA) == Moment(date(2027, 1, 5), Period.MORNING, now)


@pytest.mark.usefixtures("now")
def test_a_label_beats_the_clock() -> None:
    """Somebody who gets up at noon may still call it morning."""
    moment = resolve_moment(
        LJUBLJANA, measured_at=datetime(2027, 1, 4, 12, 30), period=Period.MORNING
    )
    assert moment.period is Period.MORNING


@pytest.mark.usefixtures("now")
def test_years_old_readings_are_welcome() -> None:
    """There is no limit on catching up."""
    moment = resolve_moment(LJUBLJANA, day=date(2009, 3, 1), period=Period.EVENING)
    assert moment.date == date(2009, 3, 1)


@pytest.mark.usefixtures("now")
@pytest.mark.parametrize(
    ("day", "period", "expected"),
    [
        (date(2026, 1, 4), Period.MORNING, datetime(2026, 1, 4, 7, tzinfo=UTC)),
        (date(2026, 1, 4), Period.EVENING, datetime(2026, 1, 4, 19, tzinfo=UTC)),
        # Summer time.
        (date(2026, 7, 1), Period.MORNING, datetime(2026, 7, 1, 6, tzinfo=UTC)),
        (date(2026, 7, 1), Period.EVENING, datetime(2026, 7, 1, 18, tzinfo=UTC)),
    ],
)
def test_an_unknown_time_is_eight_oclock(
    day: date, period: Period, expected: datetime
) -> None:
    """In the morning or in the evening, where the user is."""
    moment = resolve_moment(LJUBLJANA, day=day, period=period)
    assert moment == Moment(day, period, expected)


@pytest.mark.parametrize(
    ("zone", "period"),
    [
        # The clock stands at 03:00 in New York and at 13:30 in Kolkata.
        ("America/New_York", Period.MORNING),
        ("Asia/Kolkata", Period.EVENING),
    ],
)
def test_an_assumed_time_is_never_in_the_future(
    now: datetime, zone: str, period: Period
) -> None:
    """Before eight o'clock has come, the reading is from now."""
    moment = resolve_moment(ZoneInfo(zone), day=date(2027, 1, 5), period=period)
    assert moment == Moment(date(2027, 1, 5), period, now)


def test_the_future_is_refused(now: datetime) -> None:
    """A clock that is slightly ahead is forgiven, a prophecy is not."""
    ahead = now + timedelta(minutes=1)
    assert resolve_moment(LJUBLJANA, measured_at=ahead).measured_at == ahead
    with _refusal(errors.IN_THE_FUTURE):
        resolve_moment(LJUBLJANA, measured_at=now + timedelta(minutes=3))


def test_an_offset_does_not_hide_the_future(now: datetime) -> None:
    """What counts is the instant, not the digits."""
    tokyo = timezone(timedelta(hours=9))
    assert resolve_moment(LJUBLJANA, measured_at=now.astimezone(tokyo))
    with _refusal(errors.IN_THE_FUTURE):
        resolve_moment(
            LJUBLJANA, measured_at=(now + timedelta(hours=1)).astimezone(tokyo)
        )


@pytest.mark.usefixtures("now")
@pytest.mark.parametrize(
    ("day", "period", "accepted"),
    [
        (date(2027, 1, 5), Period.MORNING, True),
        # It is nine in the morning, so this evening has not begun.
        (date(2027, 1, 5), Period.EVENING, False),
        (date(2027, 1, 4), Period.EVENING, True),
        (date(2027, 1, 6), Period.MORNING, False),
    ],
)
def test_a_date_must_have_begun(day: date, period: Period, accepted: bool) -> None:
    """The guard against the future covers dates and labels as well."""
    if accepted:
        assert resolve_moment(LJUBLJANA, day=day, period=period).date == day
    else:
        with _refusal(errors.IN_THE_FUTURE):
            resolve_moment(LJUBLJANA, day=day, period=period)


@pytest.mark.usefixtures("now")
def test_today_depends_on_where_the_user_is() -> None:
    """At 09:00 in Ljubljana it is already evening in Auckland."""
    auckland = ZoneInfo("Pacific/Auckland")
    assert resolve_moment(auckland, day=date(2027, 1, 5), period=Period.EVENING)


@pytest.mark.usefixtures("now")
def test_absurd_dates_are_refused() -> None:
    """The year 26 is a typing mistake, in either form."""
    with _refusal(errors.TOO_LONG_AGO):
        resolve_moment(LJUBLJANA, day=date(26, 1, 5), period=Period.MORNING)
    with _refusal(errors.TOO_LONG_AGO):
        resolve_moment(LJUBLJANA, measured_at=datetime(1, 1, 1, tzinfo=UTC))


@pytest.mark.usefixtures("now")
def test_the_time_must_be_unambiguous() -> None:
    """A date alone is too little and a date with a time is too much."""
    with _refusal(errors.DATE_NEEDS_PERIOD):
        resolve_moment(LJUBLJANA, day=date(2027, 1, 4))
    with _refusal(errors.DATE_AND_TIMESTAMP):
        resolve_moment(
            LJUBLJANA, day=date(2027, 1, 4), measured_at=datetime(2027, 1, 4, 8)
        )


def test_repeating_a_timed_reading_changes_nothing(ana: User, now: datetime) -> None:
    """A client may safely send the same thing twice."""
    moment = Moment(date(2027, 1, 5), Period.MORNING, now)
    first, created = add_reading(ana, moment, NUMBERS)
    assert created
    assert add_reading(ana, moment, NUMBERS) == (first, False)
    assert add_reading(ana, moment, Measurement(130, 85, 70))[1]


def test_twins_of_different_users_are_unrelated(
    ana: User, bor: User, now: datetime
) -> None:
    """Two people can have the same reading at the same time."""
    moment = Moment(date(2027, 1, 5), Period.MORNING, now)
    add_reading(ana, moment, NUMBERS)
    assert add_reading(bor, moment, NUMBERS)[1]


def test_several_readings_can_share_a_morning(ana: User) -> None:
    """Old readings without a time are never taken for one another."""
    moment = Moment(date(2027, 1, 5), Period.MORNING)
    add_reading(ana, moment, NUMBERS)
    add_reading(ana, moment, NUMBERS)
    assert Reading.objects.filter(user=ana).count() == 2


def test_readings_are_in_order(ana: User) -> None:
    """By day, morning before evening, then by time."""
    day = date(2027, 1, 4)
    late = Moment(day, Period.EVENING, datetime(2027, 1, 4, 20, tzinfo=UTC))
    early = Moment(day, Period.EVENING, datetime(2027, 1, 4, 18, tzinfo=UTC))
    morning = Moment(day, Period.MORNING)
    before = Moment(date(2027, 1, 3), Period.EVENING)
    for moment in (late, early, morning, before):
        add_reading(ana, moment, NUMBERS)
    stored = [
        Moment(reading.date, Period(reading.period), reading.measured_at)
        for reading in Reading.objects.all()
    ]
    assert stored == [before, morning, early, late]


def test_correcting_numbers_keeps_the_time(ana: User, now: datetime) -> None:
    """Leaving the time out does not move a reading to today."""
    then = Moment(
        date(2026, 5, 1), Period.EVENING, datetime(2026, 5, 1, 18, tzinfo=UTC)
    )
    reading = add_reading(ana, then, NUMBERS)[0]
    moment = resolve_change(reading, LJUBLJANA)
    assert moment == then
    change_reading(reading, moment, Measurement(118, 77, 58))
    reading.refresh_from_db()
    assert reading.values == (118, 77, 58)
    assert resolve_change(reading, LJUBLJANA, period=Period.MORNING) == Moment(
        then.date, Period.MORNING, then.measured_at
    )
    assert resolve_change(reading, LJUBLJANA, measured_at=now).measured_at == now


@pytest.mark.usefixtures("now")
def test_an_old_reading_without_a_time_gets_one_with_a_new_date(ana: User) -> None:
    """Correcting only its numbers does not invent a time."""
    then = Moment(date(2026, 1, 4), Period.MORNING)
    reading = add_reading(ana, then, NUMBERS)[0]
    assert resolve_change(reading, LJUBLJANA) == then
    moved = resolve_change(
        reading, LJUBLJANA, day=date(2026, 1, 3), period=Period.MORNING
    )
    assert moved.measured_at == datetime(2026, 1, 3, 7, tzinfo=UTC)


@pytest.mark.usefixtures("now")
def test_a_correction_cannot_reach_the_future(ana: User) -> None:
    """Relabelling this morning as this evening has to wait until noon."""
    reading = add_reading(ana, Moment(date(2027, 1, 5), Period.MORNING), NUMBERS)[0]
    with _refusal(errors.IN_THE_FUTURE):
        resolve_change(reading, LJUBLJANA, period=Period.EVENING)
