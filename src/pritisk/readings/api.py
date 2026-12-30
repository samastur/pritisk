"""The readings endpoints."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, TypedDict

from django.http import HttpRequest
from django.shortcuts import get_object_or_404
from ninja import Query, Router, Status

from pritisk.accounts.models import User
from pritisk.readings.models import Period, Reading
from pritisk.readings.schemas import (
    ErrorOut,
    MeOut,
    ReadingIn,
    ReadingOut,
    ReadingsFilter,
    ReadingsOut,
)
from pritisk.readings.services import (
    Measurement,
    add_reading,
    change_reading,
    resolve_change,
    resolve_moment,
)


class When(TypedDict):
    """The arguments that say when a reading was taken."""

    day: date | None
    period: Period | None
    measured_at: datetime | None


router = Router(tags=["readings"])

ERRORS = {frozenset({401, 403, 422}): ErrorOut}
ERRORS_WITH_404 = {frozenset({401, 403, 404, 422}): ErrorOut}


def _caller(request: HttpRequest) -> User:
    """Return the user that authentication found."""
    if not isinstance(request.user, User):
        raise TypeError("Every endpoint here needs authentication.")
    return request.user


def _present(reading: Reading) -> dict[str, Any]:
    """Describe a reading as ReadingOut does."""
    return {"id": reading.pk, **reading.as_dict()}


def _when(payload: ReadingIn) -> When:
    """Pick out what a payload says about the time."""
    return {
        "day": payload.date,
        "period": payload.period,
        "measured_at": payload.measured_at,
    }


def _numbers(payload: ReadingIn) -> Measurement:
    """Pick out, and check, what a payload says was measured."""
    return Measurement(payload.systolic, payload.diastolic, payload.pulse)


@router.get(
    "/me", response={200: MeOut, **ERRORS}, operation_id="me", summary="Who am I?"
)
def me(request: HttpRequest) -> dict[str, str]:
    """Return the account a token belongs to. Handy for checking a token."""
    user = _caller(request)
    return {"name": user.username, "time_zone": user.time_zone}


@router.get(
    "/readings/",
    response={200: ReadingsOut, **ERRORS},
    operation_id="list_readings",
)
def list_readings(
    request: HttpRequest, filters: Query[ReadingsFilter]
) -> dict[str, Any]:
    """Return readings, oldest first; all of them unless filtered."""
    readings = Reading.objects.filter(user=_caller(request)).select_related("user")
    if filters.first is not None:
        readings = readings.filter(date__gte=filters.first)
    if filters.last is not None:
        readings = readings.filter(date__lte=filters.last)
    if filters.period is not None:
        readings = readings.filter(period=filters.period)
    return {"readings": [_present(reading) for reading in readings]}


@router.post(
    "/readings/",
    response={201: ReadingOut, 200: ReadingOut, **ERRORS},
    operation_id="add_reading",
)
def create_reading(request: HttpRequest, payload: ReadingIn) -> Status:
    """Store a reading, taken now or earlier.

    Sending the same numbers for the same exact time again returns the
    stored reading with status 200, so a failed request is safe to repeat.
    """
    user = _caller(request)
    moment = resolve_moment(user.zone, **_when(payload))
    reading, created = add_reading(user, moment, _numbers(payload))
    return Status(201 if created else 200, _present(reading))


@router.get(
    "/readings/{int:pk}/",
    response={200: ReadingOut, **ERRORS_WITH_404},
    operation_id="get_reading",
)
def get_reading(request: HttpRequest, pk: int) -> dict[str, Any]:
    """Return one reading."""
    return _present(get_object_or_404(Reading, pk=pk, user=_caller(request)))


@router.put(
    "/readings/{int:pk}/",
    response={200: ReadingOut, **ERRORS_WITH_404},
    operation_id="replace_reading",
)
def replace_reading(
    request: HttpRequest, pk: int, payload: ReadingIn
) -> dict[str, Any]:
    """Correct a reading. Leave out the time fields to keep its time."""
    user = _caller(request)
    reading = get_object_or_404(Reading, pk=pk, user=user)
    moment = resolve_change(reading, user.zone, **_when(payload))
    change_reading(reading, moment, _numbers(payload))
    return _present(reading)


@router.delete(
    "/readings/{int:pk}/",
    response={204: None, **ERRORS_WITH_404},
    operation_id="delete_reading",
)
def delete_reading(request: HttpRequest, pk: int) -> Status:
    """Delete a reading for good."""
    get_object_or_404(Reading, pk=pk, user=_caller(request)).delete()
    return Status(204, None)
