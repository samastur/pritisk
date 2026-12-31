import json
from datetime import date, datetime
from typing import Any

import pytest
from django.db import IntegrityError
from django.test import Client
from pytest_django import DjangoAssertNumQueries

from pritisk.accounts.models import ApiToken, User
from pritisk.core.management.commands.export_openapi import SCHEMA_PATH
from pritisk.readings.models import Period, Reading
from pritisk.readings.services import Measurement, Moment, add_reading

READINGS = "/api/readings/"
NUMBERS = {"systolic": 121, "diastolic": 79, "pulse": 61}


class Api:
    """A client of the API that holds a token and no cookies."""

    def __init__(self, token: str) -> None:
        # The CSRF check is on, as it is for real clients.
        self.client = Client(
            enforce_csrf_checks=True, headers={"Authorization": f"Bearer {token}"}
        )

    def call(
        self, method: str, path: str, payload: object = None
    ) -> tuple[int, dict[str, Any]]:
        """Send JSON; return the status and what came back."""
        response = self.client.generic(
            method,
            path,
            data=b"" if payload is None else _json(payload),
            content_type="application/json",
        )
        return response.status_code, response.json() if response.content else {}

    def post(self, **payload: object) -> tuple[int, dict[str, Any]]:
        """Send a reading with ordinary numbers, plus whatever is given."""
        return self.call("POST", READINGS, NUMBERS | payload)


def _json(payload: object) -> bytes:
    """Encode a payload; a string is taken to be encoded already."""
    return (
        payload.encode() if isinstance(payload, str) else json.dumps(payload).encode()
    )


@pytest.fixture
def api(now: datetime, ana: User) -> Api:
    """Ana's client, on the morning of 5 January 2027."""
    return Api(ApiToken.issue(ana, "Watch")[1])


def _add(user: User, day: date, period: Period = Period.MORNING) -> Reading:
    """Store a reading directly."""
    return add_reading(user, Moment(day, period), Measurement(121, 79, 61))[0]


def test_three_numbers_are_enough(api: Api) -> None:
    """Without a time, the reading is from now, in the user's time zone."""
    status, body = api.post()
    assert status == 201
    assert body == {
        "id": body["id"],
        "date": "2027-01-05",
        "period": "morning",
        "measured_at": "2027-01-05T09:00:00+01:00",
        **NUMBERS,
    }


@pytest.mark.parametrize(
    ("time_fields", "expected"),
    [
        (
            {"date": "2019-08-02", "period": "evening"},
            ("2019-08-02", "evening", "2019-08-02T20:00:00+02:00"),
        ),
        (
            {"measured_at": "2026-07-01T04:15:00Z"},
            ("2026-07-01", "morning", "2026-07-01T06:15:00+02:00"),
        ),
        (
            {"measured_at": "2026-07-01T20:15"},
            ("2026-07-01", "evening", "2026-07-01T20:15:00+02:00"),
        ),
        (
            {"measured_at": "2026-07-01T12:10", "period": "morning"},
            ("2026-07-01", "morning", "2026-07-01T12:10:00+02:00"),
        ),
    ],
)
def test_older_readings_can_be_added(
    api: Api, time_fields: dict[str, str], expected: tuple[str, str, str]
) -> None:
    """With a date and label, or with an exact time."""
    status, body = api.post(**time_fields)
    assert status == 201
    assert (body["date"], body["period"], body["measured_at"]) == expected


@pytest.mark.parametrize(
    ("fields", "code"),
    [
        ({"measured_at": "2027-01-05T09:30:00+01:00"}, "PRT-READ-0001"),
        ({"date": "2027-01-05", "period": "evening"}, "PRT-READ-0001"),
        ({"date": "0027-01-05", "period": "evening"}, "PRT-READ-0002"),
        (
            {"date": "2027-01-04", "measured_at": "2027-01-04T08:00"},
            "PRT-READ-0003",
        ),
        ({"date": "2027-01-04"}, "PRT-READ-0004"),
        ({"systolic": 12}, "PRT-READ-0005"),
        ({"systolic": 70, "diastolic": 110}, "PRT-READ-0008"),
        ({"pulse": None}, "PRT-CORE-0002"),
        ({"period": "night"}, "PRT-CORE-0002"),
        # Each of these could be stored as the wrong time.
        ({"timestamp": "2026-07-01T04:15:00Z"}, "PRT-CORE-0002"),
        ({"measured_at": "2026-07-01"}, "PRT-CORE-0002"),
        ({"measured_at": 1782900000}, "PRT-CORE-0002"),
        ({"measured_at": "1782900000"}, "PRT-CORE-0002"),
    ],
)
def test_bad_readings_are_refused(
    api: Api, fields: dict[str, object], code: str
) -> None:
    """With a stable code, and nothing is stored."""
    status, body = api.post(**fields)
    assert status == 422
    assert body["error"]["code"] == code
    assert body["error"]["message"]
    assert not Reading.objects.exists()


def test_a_misspelt_field_is_named(api: Api) -> None:
    """The details say which field to look at."""
    body = api.post(timestamp="2026-07-01T04:15:00Z")[1]
    assert body["error"]["details"]["fields"][0]["field"] == "timestamp"


def test_a_body_that_is_not_json(api: Api) -> None:
    """Even this gets the usual shape of error."""
    status, body = api.call("POST", READINGS, "systolic=120")
    assert status == 400
    assert body["error"]["code"] == "PRT-CORE-0004"


def test_repeating_a_request_is_safe(api: Api) -> None:
    """The second answer has the same reading and status 200."""
    first = api.post(measured_at="2027-01-05T07:30:00+01:00")
    second = api.post(measured_at="2027-01-05T06:30:00Z")
    assert (first[0], second[0]) == (201, 200)
    assert first[1] == second[1]


def test_listing_and_filtering(api: Api, ana: User, bor: User) -> None:
    """Both ends of a range are included; other people's readings never."""
    _add(ana, date(2025, 12, 31), Period.EVENING)
    _add(ana, date(2026, 1, 1), Period.EVENING)
    _add(ana, date(2026, 1, 1))
    _add(ana, date(2026, 12, 31))
    _add(bor, date(2026, 6, 1))

    def dates(query: str = "") -> list[str]:
        return [
            f"{reading['date']} {reading['period'][0]}"
            for reading in api.call("GET", READINGS + query)[1]["readings"]
        ]

    assert dates() == ["2025-12-31 e", "2026-01-01 m", "2026-01-01 e", "2026-12-31 m"]
    assert dates("?from=2026-01-01&to=2026-12-31") == dates()[1:]
    assert dates("?to=2026-01-01&period=evening") == ["2025-12-31 e", "2026-01-01 e"]


def test_listing_does_not_query_once_per_reading(
    api: Api, ana: User, django_assert_max_num_queries: DjangoAssertNumQueries
) -> None:
    """Years of readings come out in a handful of queries."""
    for day in range(1, 29):
        _add(ana, date(2026, 2, day))
    with django_assert_max_num_queries(5):
        assert len(api.call("GET", READINGS)[1]["readings"]) == 28


def test_reading_correcting_and_deleting_one(api: Api, ana: User) -> None:
    """A correction without a time keeps the time."""
    path = f"{READINGS}{_add(ana, date(2026, 5, 1)).pk}/"
    assert api.call("GET", path)[1]["systolic"] == 121

    status, body = api.call("PUT", path, NUMBERS | {"systolic": 118})
    assert status == 200
    assert (body["systolic"], body["date"]) == (118, "2026-05-01")

    assert api.call("DELETE", path) == (204, {})
    assert api.call("GET", path)[0] == 404


@pytest.mark.parametrize("method", ["GET", "PUT", "DELETE"])
def test_other_peoples_readings_do_not_exist(api: Api, bor: User, method: str) -> None:
    """The answer is the same as for a reading that never was."""
    path = f"{READINGS}{_add(bor, date(2026, 5, 1)).pk}/"
    payload = NUMBERS if method == "PUT" else None
    status, body = api.call(method, path, payload)
    assert status == 404
    assert body["error"]["code"] == "PRT-CORE-0003"
    assert Reading.objects.filter(user=bor).exists()


def test_a_token_can_be_checked(api: Api, ana: User) -> None:
    """And its use is noted."""
    assert api.call("GET", "/api/me") == (
        200,
        {"name": "Ana", "time_zone": "Europe/Ljubljana"},
    )
    assert ApiToken.objects.get(user=ana).last_used_at is not None


@pytest.mark.django_db
def test_strangers_get_nothing() -> None:
    """No token and no session."""
    response = Client().get(READINGS)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "PRT-ACC-0001"


@pytest.mark.parametrize("why", ["revoked", "disabled", "login code"])
def test_a_token_that_is_no_good(ana: User, why: str) -> None:
    """Revoked tokens, locked accounts and login codes are all refused."""
    token, raw = ApiToken.issue(ana, "Watch")
    if why == "revoked":
        token.delete()
    elif why == "disabled":
        User.objects.filter(pk=ana.pk).update(is_active=False)
    else:
        raw = ana.issue_login_code()
    status, body = Api(raw).post()
    assert status == 401
    assert body["error"]["code"] == "PRT-ACC-0002"


def test_the_web_page_uses_its_session(ana: User) -> None:
    """A session works too, but only with a CSRF token."""
    client = Client(enforce_csrf_checks=True)
    client.force_login(ana, "pritisk.accounts.backends.LoginCodeBackend")
    assert client.get(READINGS).status_code == 200
    refused = client.post(READINGS, NUMBERS, content_type="application/json")
    assert refused.status_code == 403
    assert refused.json()["error"]["code"] == "PRT-ACC-0003"

    client.get("/account/")
    accepted = client.post(
        READINGS,
        NUMBERS,
        content_type="application/json",
        headers={"X-CSRFToken": client.cookies["csrftoken"].value},
    )
    assert accepted.status_code == 201


def test_surprises_are_logged_and_not_shown(
    api: Api, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The client learns only that something broke."""

    def explode(*args: object) -> None:
        raise RuntimeError("secret detail")

    monkeypatch.setattr("pritisk.readings.api.add_reading", explode)
    status, body = api.post()
    assert status == 500
    assert body["error"]["code"] == "PRT-CORE-0001"
    assert "secret detail" not in str(body)
    assert "secret detail" in caplog.text


def test_tokens_cannot_be_managed_through_the_api(api: Api) -> None:
    """A stolen token must not be able to make itself permanent."""
    paths = json.loads(SCHEMA_PATH.read_text("utf-8"))["paths"]
    assert set(paths) == {"/api/me", "/api/readings/", "/api/readings/{pk}/"}
    assert api.client.post("/account/tokens/", {"name": "x"}).status_code in {302, 403}


@pytest.mark.django_db
def test_an_impossible_period_cannot_be_stored(ana: User) -> None:
    """The database itself guards the label."""
    with pytest.raises(IntegrityError):
        Reading.objects.create(
            user=ana, date=date(2026, 1, 1), period="night", **NUMBERS
        )
