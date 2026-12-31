"""What the API accepts and returns."""

from __future__ import annotations

import datetime as dt
from typing import Annotated, Any

from ninja import Schema
from pydantic import AwareDatetime, BeforeValidator, ConfigDict, Field

from pritisk.readings.models import Period


def _date_and_time(value: Any) -> Any:  # noqa: ANN401
    """Refuse what pydantic would quietly read as a time.

    A bare date would become midnight, and a number a Unix timestamp that
    may be in seconds or in milliseconds.
    """
    if isinstance(value, str) and ":" in value:
        return value
    if value is None or isinstance(value, dt.datetime):
        return value
    raise ValueError("must be a date and time such as 2027-01-05T07:30:00+01:00")


class ReadingIn(Schema):
    """A reading to store or correct.

    Leave out every time field to mean now or, when correcting, to keep the
    time as it is.
    """

    # A misspelt field name would otherwise be ignored, and the reading
    # stored as if it had been taken just now.
    model_config = ConfigDict(extra="forbid")

    systolic: int = Field(description="In mm Hg, from 40 to 300.")
    diastolic: int = Field(description="In mm Hg, from 20 to 200.")
    pulse: int = Field(description="In beats per minute, from 20 to 300.")
    measured_at: Annotated[dt.datetime | None, BeforeValidator(_date_and_time)] = Field(
        None,
        description=(
            "The exact time. Without an offset, it is in the user's time zone. "
            "It cannot be in the future."
        ),
    )
    date: dt.date | None = Field(
        None,
        description=(
            "The day, when the exact time is not known. Needs period, and the "
            "time is taken to be 08:00 for morning or 20:00 for evening."
        ),
    )
    period: Period | None = Field(
        None,
        description=(
            "Morning is before noon. Worked out from the time if left out; "
            "required with date."
        ),
    )


class ReadingsFilter(Schema):
    """Which readings to return."""

    first: dt.date | None = Field(None, alias="from", description="First day.")
    last: dt.date | None = Field(None, alias="to", description="Last day, included.")
    period: Period | None = None


class ReadingOut(Schema):
    """A stored reading."""

    id: int
    date: dt.date
    period: Period
    measured_at: AwareDatetime | None = Field(
        description=(
            "In the user's time zone. Null only for old readings that were "
            "stored without a time."
        )
    )
    systolic: int
    diastolic: int
    pulse: int


class ReadingsOut(Schema):
    """Readings, oldest first."""

    readings: list[ReadingOut]


class MeOut(Schema):
    """Whose token this is."""

    name: str
    time_zone: str


class ErrorBody(Schema):
    """What went wrong."""

    code: str = Field(description="Stable, such as PRT-READ-0001.")
    message: str = Field(description="For people; the wording may change.")
    details: dict[str, Any]


class ErrorOut(Schema):
    """The shape of every error."""

    error: ErrorBody
