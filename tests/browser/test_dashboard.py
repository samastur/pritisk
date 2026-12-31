import re
from datetime import UTC, date, datetime, timedelta

import pytest
from django.utils import timezone
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from pritisk.accounts.models import User
from pritisk.readings.management.commands.seed_demo import invent
from pritisk.readings.models import Period, Reading
from pritisk.readings.services import Measurement, Moment, add_reading

pytestmark = pytest.mark.browser


def _today(user: User) -> date:
    """The date where the user is."""
    return timezone.now().astimezone(user.zone).date()


def _add(user: User, day: date, systolic: int = 121) -> Reading:
    """Store a morning reading without an exact time."""
    moment = Moment(day, Period.MORNING)
    return add_reading(user, moment, Measurement(systolic, 79, 61))[0]


def _open(page: Page, live_server: LiveServer, query: str = "") -> None:
    """Open the dashboard and wait for its readings."""
    page.goto(f"{live_server.url}/{query}")
    expect(page.locator("#status")).not_to_contain_text("Loading")


def _open_form(page: Page) -> None:
    """Unfold the form for adding a reading, which starts closed."""
    expect(page.locator("#add-form")).to_be_hidden()
    page.locator("#add > summary").click()
    expect(page.locator("#add-form")).to_be_visible()


def _fill(page: Page, systolic: int, diastolic: int, pulse: int) -> None:
    """Type three numbers into the form for adding a reading."""
    _open_form(page)
    form = page.locator("#add-form")
    form.get_by_label("Systolic").fill(str(systolic))
    form.get_by_label("Diastolic").fill(str(diastolic))
    form.get_by_label("Pulse").fill(str(pulse))


def _count(page: Page) -> str:
    """Return the number of readings the summary shows."""
    return page.locator("[data-tile=count]").inner_text()


def _drag(page: Page, start: float, end: float) -> None:
    """Drag across the first chart, between two shares of its width."""
    canvas = page.locator("[data-chart=systolic] canvas")
    canvas.scroll_into_view_if_needed()
    box = canvas.bounding_box()
    assert box
    y = box["y"] + box["height"] / 2
    page.mouse.move(box["x"] + start * box["width"], y)
    page.mouse.down()
    page.mouse.move(box["x"] + end * box["width"], y, steps=5)


def test_adding_a_reading_taken_now(
    cara_page: Page, live_server: LiveServer, cara: User
) -> None:
    """Three numbers and Enter, starting from an empty diary."""
    _open(cara_page, live_server)
    expect(cara_page.locator("#status")).to_contain_text("No readings yet")
    _fill(cara_page, 124, 82, 58)
    cara_page.keyboard.press("Enter")

    expect(cara_page.locator("#add-form [data-message]")).to_contain_text(
        "Saved 124/82, pulse 58"
    )
    expect(cara_page.locator("[data-tile=latest]")).to_contain_text("124/82, 58")
    expect(cara_page.locator("#charts")).to_be_visible()
    # Ready for the next one.
    expect(cara_page.locator("#add-systolic")).to_be_focused()
    expect(cara_page.locator("#add-systolic")).to_have_value("")
    reading = Reading.objects.get(user=cara)
    assert reading.measured_at is not None
    assert datetime.now(UTC) - reading.measured_at < timedelta(minutes=1)


def test_adding_an_older_reading_by_its_date(
    cara_page: Page, live_server: LiveServer, cara: User
) -> None:
    """Only the day and its half are known."""
    _open(cara_page, live_server)
    _fill(cara_page, 131, 85, 66)
    cara_page.get_by_role("radio", name="Earlier").check()
    cara_page.locator("#add-date").fill("2024-02-29")
    cara_page.locator("#add-period").select_option("evening")
    cara_page.locator("#add-form").get_by_role("button", name="Save").click()

    expect(cara_page.locator("#add-form [data-message]")).to_contain_text(
        "Thu, 29 Feb 2024, 20:00"
    )
    reading = Reading.objects.get(user=cara)
    assert (reading.date, reading.period) == (date(2024, 2, 29), "evening")
    assert reading.measured_at == datetime(2024, 2, 29, 19, tzinfo=UTC)


def test_adding_an_older_reading_by_its_time(
    cara_page: Page, live_server: LiveServer, cara: User
) -> None:
    """The time is the user's, wherever the browser thinks it is."""
    _open(cara_page, live_server)
    _fill(cara_page, 131, 85, 66)
    cara_page.get_by_role("radio", name="Earlier").check()
    cara_page.locator("#add-date").fill("2026-07-01")
    cara_page.locator("#add-time").fill("06:30")
    expect(cara_page.locator("#add-period")).to_be_hidden()
    cara_page.locator("#add-form").get_by_role("button", name="Save").click()

    expect(cara_page.locator("#add-form [data-message]")).to_contain_text("06:30")
    reading = Reading.objects.get(user=cara)
    assert reading.measured_at == datetime(2026, 7, 1, 4, 30, tzinfo=UTC)
    assert reading.period == "morning"


def test_a_refused_reading_keeps_what_was_typed(
    cara_page: Page, live_server: LiveServer, cara: User
) -> None:
    """The server's explanation is shown and nothing is lost."""
    _open(cara_page, live_server)
    _fill(cara_page, 80, 120, 60)
    cara_page.keyboard.press("Enter")
    expect(cara_page.locator("#add-form [data-message]")).to_have_text(
        "Systolic pressure must be higher than diastolic."
    )
    expect(cara_page.locator("#add-systolic")).to_have_value("80")
    assert not Reading.objects.filter(user=cara).exists()


def test_correcting_and_deleting(
    cara_page: Page, live_server: LiveServer, cara: User
) -> None:
    """Both happen in a dialog opened from the table."""
    reading = _add(cara, _today(cara) - timedelta(days=3))
    _open(cara_page, live_server)
    cara_page.get_by_role("button", name="Table", exact=True).click()
    cara_page.get_by_role("button", name=re.compile("^Edit ")).click()
    dialog = cara_page.locator("#edit-dialog")
    dialog.get_by_label("Systolic").fill("118")
    dialog.get_by_role("button", name="Save").click()

    expect(dialog).to_be_hidden()
    expect(cara_page.locator("#table")).to_contain_text("118")
    before = reading.date
    reading.refresh_from_db()
    assert (reading.systolic, reading.date) == (118, before)

    cara_page.get_by_role("button", name=re.compile("^Edit ")).click()
    dialog.get_by_role("button", name="Delete").click()
    question = cara_page.locator("#confirm-dialog")
    expect(question).to_contain_text("Delete 118/79")
    question.get_by_role("button", name="Cancel").click()
    expect(dialog).to_be_visible()
    assert Reading.objects.filter(pk=reading.pk).exists()

    dialog.get_by_role("button", name="Delete").click()
    question.get_by_role("button", name="Yes, go ahead").click()
    expect(cara_page.locator("#status")).to_contain_text("No readings yet")
    assert not Reading.objects.filter(pk=reading.pk).exists()


def test_choosing_periods(cara_page: Page, live_server: LiveServer, cara: User) -> None:
    """Presets, years, steps and free dates all lead to the right readings."""
    today = _today(cara)
    _add(cara, today - timedelta(days=5))
    _add(cara, today - timedelta(days=45))
    _add(cara, today - timedelta(days=200))
    _add(cara, date(2023, 6, 1))
    _add(cara, date(2024, 6, 1))
    _add(cara, date(2024, 6, 2))
    _open(cara_page, live_server)
    assert _count(cara_page) == "3"

    for name, count in [("30 days", "1"), ("90 days", "2"), ("All", "6")]:
        button = cara_page.get_by_role("button", name=name, exact=True)
        button.click()
        expect(button).to_have_attribute("aria-pressed", "true")
        assert _count(cara_page) == count

    cara_page.locator("#year").select_option("2024")
    assert _count(cara_page) == "2"
    cara_page.get_by_role("button", name="Previous period").click()
    assert _count(cara_page) == "1"
    expect(cara_page.locator("#from")).to_have_value("2023-01-01")

    cara_page.locator("#from").fill("2023-06-01")
    cara_page.locator("#to").fill("2024-06-01")
    expect(cara_page.locator("[data-tile=count]")).to_have_text("2")

    # The choice is in the address, so it survives a reload.
    cara_page.reload()
    expect(cara_page.locator("[data-tile=count]")).to_have_text("2")
    expect(cara_page.locator("#to")).to_have_value("2024-06-01")


def test_an_empty_period_says_so(
    cara_page: Page, live_server: LiveServer, cara: User
) -> None:
    """No charts without readings."""
    _add(cara, date(2024, 6, 1))
    _open(cara_page, live_server, "?range=30d")
    expect(cara_page.locator("#status")).to_have_text("No readings in this period.")
    expect(cara_page.locator("#charts")).to_be_hidden()


def test_years_of_readings(
    cara_page: Page, live_server: LiveServer, cara: User
) -> None:
    """Long periods are condensed and years can be compared."""
    Reading.objects.bulk_create(invent(cara, _today(cara), 3))
    _open(cara_page, live_server, "?range=all")
    systolic = cara_page.locator("[data-chart=systolic]")
    expect(systolic).to_contain_text("Weekly average")
    expect(cara_page.locator("#average")).to_be_hidden()

    cara_page.get_by_role("button", name="Compare years").click()
    last_year = str(_today(cara).year - 1)
    expect(systolic.locator("[data-series-legend]")).to_contain_text(last_year)
    expect(cara_page.locator("#dates")).to_be_hidden()

    cara_page.get_by_role("button", name="Table", exact=True).click()
    rows = cara_page.locator(".compare-table tbody tr")
    expect(rows).to_have_count(12)
    expect(cara_page.locator(".compare-table thead")).to_contain_text(last_year)


def test_reading_values_off_a_chart(
    cara_page: Page, live_server: LiveServer, cara: User
) -> None:
    """The pointer and the arrow keys show the same details."""
    today = _today(cara)
    _add(cara, today - timedelta(days=20), 111)
    _add(cara, today - timedelta(days=2), 133)
    _open(cara_page, live_server, "?range=30d")
    chart = cara_page.locator("[data-chart=systolic]")
    tooltip = chart.locator(".chart-tooltip")
    canvas = chart.locator("canvas")

    canvas.hover(position={"x": 400, "y": 100})
    expect(tooltip).to_contain_text("111")
    canvas.focus()
    cara_page.keyboard.press("End")
    expect(tooltip).to_contain_text("133")
    cara_page.keyboard.press("ArrowLeft")
    expect(tooltip).to_contain_text("111")
    cara_page.keyboard.press("Escape")
    expect(tooltip).to_be_hidden()


@pytest.mark.parametrize(("start", "end"), [(0.5, 1.03), (0.995, 0.5)])
def test_zooming_in_and_out(
    cara_page: Page, live_server: LiveServer, cara: User, start: float, end: float
) -> None:
    """A drag either way, even past the edge, selects; a period button resets."""
    today = _today(cara)
    _add(cara, today - timedelta(days=300))
    _add(cara, today - timedelta(days=20))
    _open(cara_page, live_server)
    _drag(cara_page, start, end)
    tooltip = cara_page.locator("[data-chart=systolic] .chart-tooltip")
    expect(tooltip).to_contain_text(" to ")
    assert _count(cara_page) == "2"
    cara_page.mouse.up()

    expect(cara_page.locator("[data-tile=count]")).to_have_text("1")
    expect(cara_page.locator("#to")).to_have_value(today.isoformat())
    first = date.fromisoformat(cara_page.locator("#from").input_value())
    assert 170 < (today - first).days < 200
    expect(cara_page).to_have_url(re.compile(f"from={first}&to={today}"))

    cara_page.get_by_role("button", name="1 year", exact=True).click()
    expect(cara_page.locator("[data-tile=count]")).to_have_text("2")


def test_a_click_or_an_abandoned_drag_does_not_zoom(
    cara_page: Page, live_server: LiveServer, cara: User
) -> None:
    """Only a finished drag changes the period."""
    _add(cara, _today(cara) - timedelta(days=20))
    _open(cara_page, live_server)
    before = cara_page.locator("#from").input_value()
    tooltip = cara_page.locator("[data-chart=systolic] .chart-tooltip")

    _drag(cara_page, 0.5, 0.501)
    cara_page.mouse.up()
    expect(tooltip).to_contain_text("121")
    expect(cara_page.locator("#from")).to_have_value(before)

    _drag(cara_page, 0.3, 0.7)
    expect(tooltip).to_contain_text(" to ")
    cara_page.keyboard.press("Escape")
    expect(tooltip).to_be_hidden()
    cara_page.mouse.up()
    expect(cara_page.locator("#from")).to_have_value(before)


def test_compared_years_cannot_be_zoomed(
    cara_page: Page, live_server: LiveServer, cara: User
) -> None:
    """Their axis has months of many years, not days."""
    _add(cara, date(2024, 6, 1))
    _open(cara_page, live_server, "?range=compare")
    expect(cara_page.locator("#zoom-hint")).to_be_hidden()
    _drag(cara_page, 0.2, 0.8)
    cara_page.mouse.up()
    expect(cara_page.get_by_role("button", name="Compare years")).to_have_attribute(
        "aria-pressed", "true"
    )
    assert _count(cara_page) == "1"


def test_mornings_only(cara_page: Page, live_server: LiveServer, cara: User) -> None:
    """The time of day is a filter that the browser remembers."""
    yesterday = _today(cara) - timedelta(days=1)
    _add(cara, yesterday)
    add_reading(cara, Moment(yesterday, Period.EVENING), Measurement(140, 90, 70))
    _open(cara_page, live_server)
    assert _count(cara_page) == "2"
    cara_page.locator("#period").select_option("morning")
    assert _count(cara_page) == "1"
    _open(cara_page, live_server)
    assert _count(cara_page) == "1"


def test_jumping_to_a_month(
    cara_page: Page, live_server: LiveServer, cara: User
) -> None:
    """The chosen month ends up at the top of the table."""
    today = _today(cara)
    month = (today - timedelta(days=200)).strftime("%Y-%m")
    Reading.objects.bulk_create(invent(cara, today, 1))
    _open(cara_page, live_server, "?range=1y")
    cara_page.get_by_role("button", name="Table", exact=True).click()
    cara_page.locator("#month").select_option(month)
    row = cara_page.locator(f"[data-month='{month}'] + tr")
    expect(row).to_be_in_viewport()
    offset = cara_page.evaluate(
        """(month) => {
            const top = (element) => element.getBoundingClientRect().top;
            const row = document.querySelector(`[data-month='${month}'] + tr`);
            return top(row) - top(document.getElementById("table-wrap"));
        }""",
        month,
    )
    assert 0 <= offset < 100


@pytest.mark.parametrize("view", ["Charts", "Table"])
def test_a_phone_never_scrolls_sideways(
    cara_page: Page, live_server: LiveServer, cara: User, view: str
) -> None:
    """Neither the page nor the table is wider than a small screen."""
    Reading.objects.bulk_create(invent(cara, _today(cara), 1))
    # "Morning" is wider than any time.
    Reading.objects.filter(user=cara, period="morning").update(measured_at=None)
    cara_page.set_viewport_size({"width": 375, "height": 800})
    _open(cara_page, live_server)
    # As wide as fonts for reading get, so that any phone's will fit.
    cara_page.evaluate("document.body.style.fontFamily = 'Verdana, DejaVu Sans'")
    cara_page.get_by_role("button", name=view, exact=True).click()
    _open_form(cara_page)
    cara_page.get_by_role("radio", name="Earlier").check()
    assert cara_page.evaluate(
        "document.documentElement.scrollWidth <= window.innerWidth"
    )
    assert cara_page.evaluate(
        """() => {
            const wrap = document.getElementById("table-wrap");
            return wrap.scrollWidth <= wrap.clientWidth;
        }"""
    )


def test_a_session_that_ended_leads_to_the_sign_in_page(
    cara_page: Page, live_server: LiveServer, cara: User
) -> None:
    """Replacing the code elsewhere signs this page out."""
    _open(cara_page, live_server)
    cara.issue_login_code()
    _fill(cara_page, 124, 82, 58)
    cara_page.keyboard.press("Enter")
    expect(cara_page).to_have_url(re.compile(r"/login/\?next=%2F$"))
