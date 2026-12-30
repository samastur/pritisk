"""The JavaScript modules that only calculate, run in a real browser."""

from collections.abc import Callable
from typing import Any

import pytest
from playwright.sync_api import Page
from pytest_django.live_server_helper import LiveServer

pytestmark = pytest.mark.browser

Run = Callable[..., Any]


@pytest.fixture
def run(page: Page, live_server: LiveServer) -> Run:
    """Evaluate an expression that can use the modules and an argument."""
    page.goto(f"{live_server.url}/login/")

    def evaluate(expression: str, argument: object = None) -> Any:  # noqa: ANN401
        return page.evaluate(
            f"""async (arg) => {{
                const dates = await import("/static/readings/dates.js");
                const stats = await import("/static/readings/stats.js");
                return {expression};
            }}""",
            argument,
        )

    return evaluate


def _reading(date: str, systolic: int = 120, **extra: object) -> dict[str, object]:
    """Make a reading as the API returns it."""
    return {
        "id": 1,
        "date": date,
        "period": "morning",
        "measured_at": None,
        "systolic": systolic,
        "diastolic": 80,
        "pulse": 60,
        **extra,
    }


def test_the_average_over_readings(run: Run) -> None:
    """The newest counts most: (3 x 130 + 2 x 120 + 1 x 110) / 6."""
    readings = [
        _reading("2026-01-01", 200),
        _reading("2026-01-05", 110),
        _reading("2026-02-01", 120),
        _reading("2026-03-01", 130),
    ]
    averages = run(
        "stats.weightedAverages(arg.map(stats.prepare), {size: 3, mode: 'readings'})",
        readings,
    )
    assert averages[0]["systolic"] == 200
    assert averages[3]["systolic"] == pytest.approx(740 / 6)


def test_the_average_over_days_survives_a_change_of_clocks(run: Run) -> None:
    """The night of 29 March 2026 is short, but the days still count as two."""
    readings = [
        _reading("2026-03-20", 200),
        _reading("2026-03-28", 110),
        _reading("2026-03-30", 130),
    ]
    averages = run(
        "stats.weightedAverages(arg.map(stats.prepare), {size: 3, mode: 'days'})",
        readings,
    )
    assert averages[2]["systolic"] == pytest.approx((3 * 130 + 1 * 110) / 4)


def test_readings_are_ordered_by_time(run: Run) -> None:
    """Exact times count; labels stand for eight in the morning and evening."""
    readings = [
        _reading("2026-01-02", id=1, period="evening"),
        _reading("2026-01-02", id=2, measured_at="2026-01-02T13:00:00+01:00"),
        _reading("2026-01-02", id=3),
        _reading("2026-01-01", id=4, period="evening"),
    ]
    ordered = run(
        "stats.inOrder(arg.map(stats.prepare)).map((reading) => reading.id)", readings
    )
    assert ordered == [4, 3, 2, 1]


@pytest.mark.parametrize(
    ("range_", "expected"),
    [
        ("30d", ("2026-12-02", "2026-12-31")),
        ("1y", ("2026-01-01", "2026-12-31")),
        ("2024", ("2024-01-01", "2024-12-31")),
        ("all", ("2019-05-05", "2026-12-31")),
        ({"from": "2020-01-01", "to": "2020-02-01"}, ("2020-01-01", "2020-02-01")),
    ],
)
def test_periods(run: Run, range_: object, expected: tuple[str, str]) -> None:
    """Each choice covers the days its name promises, today included."""
    result = run("dates.resolveRange(arg, '2026-12-31', '2019-05-05')", range_)
    assert (result["from"], result["to"]) == expected


@pytest.mark.parametrize(
    ("range_", "direction", "expected"),
    [
        ("2025", -1, "2024"),
        ("2025", 1, "2026"),
        ("30d", -1, {"from": "2026-11-02", "to": "2026-12-01"}),
        (
            {"from": "2026-03-01", "to": "2026-03-31"},
            1,
            {"from": "2026-04-01", "to": "2026-05-01"},
        ),
    ],
)
def test_stepping_through_time(
    run: Run, range_: object, direction: int, expected: object
) -> None:
    """The neighbouring period touches this one and is as long."""
    result = run(
        "dates.shiftRange(arg.range, arg.direction, '2026-12-31', '2019-05-05')",
        {"range": range_, "direction": direction},
    )
    assert result == expected


def test_adding_months_stays_within_the_month(run: Run) -> None:
    """A year before 29 February is 28 February."""
    assert run("dates.addMonths('2024-02-29', -12)") == "2023-02-28"
    assert run("dates.addMonths('2026-01-31', 1)") == "2026-02-28"


@pytest.mark.parametrize(
    ("count", "days", "width", "unit"),
    [
        # A year of mornings fits on a desktop, reading by reading.
        (365, 365, 1080, "reading"),
        (365, 365, 280, "week"),
        (2900, 1461, 1080, "week"),
        (2900, 1461, 280, "month"),
    ],
)
def test_long_periods_are_condensed(
    run: Run, count: int, days: int, width: int, unit: str
) -> None:
    """How far depends on how much room there is."""
    assert run("stats.chooseUnit(...arg)", [count, days, width]) == unit


def test_weeks_begin_on_monday(run: Run) -> None:
    """Sunday 4 January 2026 and the Monday after are a week apart."""
    readings = [
        _reading("2026-01-04", 110),
        _reading("2026-01-05", 120),
        _reading("2026-01-11", 130),
    ]
    weeks = run("stats.condense(arg.map(stats.prepare), 'week')", readings)
    assert [week["title"] for week in weeks] == [
        "Week of 29 Dec 2025",
        "Week of 5 Jan 2026",
    ]
    assert weeks[1]["systolic"] == {"mean": 125, "low": 120, "high": 130}


def test_months_are_lined_up_by_year(run: Run) -> None:
    """Every year has twelve places, most of them possibly empty."""
    readings = [_reading("2024-02-01", 130), _reading("2025-02-03", 120)]
    years = run("stats.byYear(arg.map(stats.prepare))", readings)
    assert [year["year"] for year in years] == ["2024", "2025"]
    assert years[1]["months"][0] is None
    assert years[1]["months"][1]["systolic"]["mean"] == 120


@pytest.mark.parametrize(
    ("systolic", "diastolic", "label"),
    [
        (119, 79, "Normal"),
        (120, 79, "Elevated"),
        (119, 80, "Stage 1"),
        (130, 70, "Stage 1"),
        (139, 90, "Stage 2"),
        (140, 70, "Stage 2"),
    ],
)
def test_the_worse_pressure_decides(
    run: Run, systolic: int, diastolic: int, label: str
) -> None:
    """The limits follow the American Heart Association."""
    reading = _reading("2026-01-01", systolic, diastolic=diastolic)
    assert run("stats.category(arg).label", reading) == label


def test_a_pulse_of_exactly_one_hundred_is_typical(run: Run) -> None:
    """As it was in the tool this app grew out of."""
    assert run("[59, 60, 100, 101].map((p) => stats.band('pulse', p).label)") == [
        "Low",
        "Typical",
        "Typical",
        "High",
    ]
