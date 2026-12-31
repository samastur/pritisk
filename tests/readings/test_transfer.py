import json
from datetime import UTC, date, datetime
from typing import Any

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.serializers.json import DjangoJSONEncoder
from django.test import Client

from pritisk.accounts.models import User
from pritisk.readings import forms
from pritisk.readings.models import Period, Reading
from pritisk.readings.services import Measurement, Moment, add_reading, resolve_moment
from pritisk.readings.transfer import (
    export_readings,
    parse_file,
    plan_import,
    run_import,
)

pytestmark = pytest.mark.usefixtures("now")


def _entry(day: str = "2026-01-05", systolic: int = 121, **extra: object) -> Any:  # noqa: ANN401
    """Make an entry as the older tool writes it."""
    return {
        "date": day,
        "period": "morning",
        "systolic": systolic,
        "diastolic": 79,
        "pulse": 61,
        **extra,
    }


def _store(
    user: User, day: date, systolic: int = 121, measured_at: datetime | None = None
) -> Reading:
    """Store a morning reading."""
    moment = Moment(day, Period.MORNING, measured_at)
    return add_reading(user, moment, Measurement(systolic, 79, 61))[0]


def _counts(user: User, *entries: object) -> dict[str, int]:
    """Plan an import and return the counts that are not zero."""
    counts = plan_import(user, entries).counts
    return {kind: count for kind, count in counts.items() if count}


def _systolics(user: User) -> list[int]:
    """List what is stored, oldest first."""
    return list(Reading.objects.filter(user=user).values_list("systolic", flat=True))


@pytest.mark.parametrize(
    "text",
    [
        '{"measurements": [1]}',
        '  {"schemaVersion": 1, "year": 2026, "measurements": [1]}\n',
        'window.BLOOD_PRESSURE_DATA = {"measurements": [1]};\n',
    ],
)
def test_both_files_of_the_older_tool_are_understood(text: str) -> None:
    """One is plain JSON and the other a script."""
    assert parse_file(text) == [1]


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Pritisk",
        "[1]",
        "{}",
        '{"measurements": {}}',
        '{"schemaVersion": 2, "measurements": []}',
        "[" * 100_000,
    ],
)
def test_other_files_are_refused(text: str) -> None:
    """With an explanation instead of a crash."""
    with pytest.raises(ValidationError):
        parse_file(text)


def test_a_growing_file_can_be_imported_again(ana: User) -> None:
    """New entries are added, corrected ones updated, the rest left alone."""
    run_import(ana, [_entry(), _entry("2026-01-06", 122)])
    file = [_entry(), _entry("2026-01-06", 132), _entry("2026-01-07", 123)]
    assert _counts(ana, *file) == {"new": 1, "changed": 1, "unchanged": 1}
    assert _systolics(ana) == [121, 122], "a plan changes nothing"
    run_import(ana, file)
    assert _systolics(ana) == [121, 132, 123]
    assert _counts(ana, *file) == {"unchanged": 3}


def test_an_import_never_deletes(ana: User) -> None:
    """What the file does not mention stays."""
    _store(ana, date(2026, 3, 1))
    run_import(ana, [_entry()])
    assert Reading.objects.filter(user=ana).count() == 2


def test_other_users_are_not_touched(ana: User, bor: User) -> None:
    """Their readings neither match nor change."""
    _store(bor, date(2026, 1, 5), 150)
    assert _counts(ana, _entry()) == {"new": 1}
    run_import(ana, [_entry()])
    assert _systolics(bor) == [150]


def test_two_entries_for_one_morning_clash(ana: User) -> None:
    """Probably a mistyped date, so the user decides."""
    file = [_entry(systolic=121), _entry(systolic=127)]
    assert _counts(ana, *file) == {"clash": 2}
    run_import(ana, file)
    assert _systolics(ana) == []
    run_import(ana, file, keep_clashes=True)
    assert _systolics(ana) == [121, 127]
    assert _counts(ana, *file) == {"unchanged": 2}


def test_an_entry_that_could_correct_two_readings_clashes(ana: User) -> None:
    """There is no telling which one it means, unless it equals one."""
    _store(ana, date(2026, 1, 5), 121)
    _store(ana, date(2026, 1, 5), 127)
    assert _counts(ana, _entry(systolic=130)) == {"clash": 1}
    assert _counts(ana, _entry(systolic=127)) == {"unchanged": 1}


def test_a_correction_keeps_the_exact_time(ana: User) -> None:
    """The file knows only the morning; the reading knows more."""
    measured_at = datetime(2026, 1, 5, 6, 30, tzinfo=UTC)
    reading = _store(ana, date(2026, 1, 5), 121, measured_at)
    run_import(ana, [_entry(systolic=125)])
    reading.refresh_from_db()
    assert (reading.systolic, reading.measured_at) == (125, measured_at)


def test_new_entries_without_a_time_get_the_usual_one(ana: User) -> None:
    """And are still recognised when the same file comes again."""
    file = [_entry(), _entry(period="evening")]
    run_import(ana, file)
    assert list(Reading.objects.values_list("measured_at", flat=True)) == [
        datetime(2026, 1, 5, 7, tzinfo=UTC),
        datetime(2026, 1, 5, 19, tzinfo=UTC),
    ]
    assert _counts(ana, *file) == {"unchanged": 2}


def test_an_import_does_not_invent_times_for_old_readings(ana: User) -> None:
    """One stored without a time stays so, even when corrected."""
    reading = _store(ana, date(2026, 1, 5), 121)
    run_import(ana, [_entry(systolic=125)])
    reading.refresh_from_db()
    assert (reading.systolic, reading.measured_at) == (125, None)


def test_exact_times_are_matched_before_labels(ana: User) -> None:
    """A label cannot take a reading that a time in the file points to."""
    measured_at = datetime(2026, 1, 5, 6, 30, tzinfo=UTC)
    _store(ana, date(2026, 1, 5), 121, measured_at)
    timed = {**_entry(systolic=121), "measured_at": "2026-01-05T07:30:00+01:00"}
    assert _counts(ana, _entry(systolic=133), timed) == {"new": 1, "unchanged": 1}


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        (_entry("2027-01-06"), "A reading cannot be from the future."),
        (_entry(systolic=70), "Systolic pressure must be higher than diastolic."),
        (_entry("2026-02-30"), "This is not a complete reading."),
        (_entry(period="noon"), "This is not a complete reading."),
        (_entry(period=None), "A date needs a time of day: morning or evening."),
        ({"systolic": 120, "diastolic": 80, "pulse": 60}, "not a complete reading"),
        (
            _entry(measured_at="2026-01-09T07:30:00+01:00"),
            "This is not a complete reading.",
        ),
        ("121/79", "This is not a complete reading."),
    ],
)
def test_unusable_entries_are_reported(ana: User, entry: object, message: str) -> None:
    """They are left out and the rest goes ahead."""
    plan = run_import(ana, [_entry(), entry])
    assert [problem.position for problem in plan.problems] == [2]
    assert message in plan.problems[0].message
    assert _systolics(ana) == [121]


def test_an_export_can_be_imported_elsewhere(ana: User, bor: User) -> None:
    """Dates, labels and exact times survive, even across time zones."""
    late = datetime(2026, 6, 1, 22, 30, tzinfo=UTC)
    early = resolve_moment(ana.zone, day=date(2026, 1, 5), period=Period.MORNING)
    add_reading(ana, early, Measurement(121, 79, 61))
    add_reading(
        ana, resolve_moment(ana.zone, measured_at=late), Measurement(125, 80, 60)
    )
    bor.time_zone = "America/New_York"
    text = json.dumps(export_readings(ana), cls=DjangoJSONEncoder)
    entries = parse_file(text)
    assert _counts(ana, *entries) == {"unchanged": 2}
    run_import(bor, entries)
    fields = ("date", "period", "measured_at", "systolic", "diastolic", "pulse")
    assert list(Reading.objects.filter(user=bor).values(*fields)) == list(
        Reading.objects.filter(user=ana).values(*fields)
    )


def test_the_export_is_a_download_of_my_readings(
    ana_client: Client, ana: User, bor: User
) -> None:
    """Named after today, with nobody else's data."""
    _store(ana, date(2026, 1, 5), 121)
    _store(bor, date(2026, 1, 5), 150)
    response = ana_client.get("/data/export/")
    assert "pritisk-2027-01-05.json" in response.headers["Content-Disposition"]
    assert response.json() == {
        "schemaVersion": 1,
        "source": "pritisk",
        "measurements": [_entry()],
    }


def _upload(client: Client, content: bytes) -> Any:  # noqa: ANN401
    """Send a file to the preview."""
    file = SimpleUploadedFile("pressure-data.js", content)
    return client.post("/data/import/", {"file": file})


def test_importing_through_the_pages(ana_client: Client, ana: User) -> None:
    """Preview, confirm, done; the preview itself stores nothing."""
    _store(ana, date(2026, 1, 6), 111)
    entries = [
        _entry(),
        _entry("2026-01-06", 122),
        _entry("2026-01-07", 123),
        _entry("2026-01-07", 124),
        _entry("2028-01-07"),
    ]
    content = f"window.DATA = {json.dumps({'measurements': entries})};"
    response = _upload(ana_client, content.encode())
    page = response.content.decode()
    for text in ("111/79, 61", "122/79, 61", "124/79, 61", "Entry 5:", "2028-01-07"):
        assert text in page
    assert _systolics(ana) == [111]

    payload = response.context["form"].initial["entries"]
    response = ana_client.post("/data/import/confirm/", {"entries": payload})
    assert response.headers["Location"] == "/"
    assert "1 added, 1 corrected" in ana_client.get("/").content.decode()
    assert _systolics(ana) == [121, 122]

    ana_client.post("/data/import/confirm/", {"entries": payload, "keep_clashes": "on"})
    assert _systolics(ana) == [121, 122, 123, 124]


@pytest.mark.parametrize("content", [b"\xff\xfe", b"{}", b""])
def test_a_bad_file_is_explained(ana_client: Client, content: bytes) -> None:
    """On the page it was chosen on."""
    response = _upload(ana_client, content)
    assert response.status_code == 422
    assert "errorlist" in response.content.decode()


def test_a_huge_file_is_refused(
    ana_client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Before it is read."""
    monkeypatch.setattr(forms, "MAX_FILE_SIZE", 10)
    response = _upload(ana_client, b'{"measurements": []}')
    assert "larger than 2 MB" in response.content.decode()


def test_a_tampered_confirmation_imports_nothing(ana_client: Client, ana: User) -> None:
    """The entries come back through the browser, so they are checked."""
    response = ana_client.post("/data/import/confirm/", {"entries": "{"})
    assert response.headers["Location"] == "/data/"
    assert "Nothing was imported" in ana_client.get("/data/").content.decode()


@pytest.mark.parametrize("path", ["/data/", "/data/export/"])
def test_strangers_cannot_reach_the_data(client: Client, path: str) -> None:
    """Both pages need a signed-in user."""
    assert client.get(path).headers["Location"] == f"/login/?next={path}"
