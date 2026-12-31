import json
from datetime import date
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from pritisk.accounts.models import User
from pritisk.readings.models import Reading
from pritisk.readings.transfer import run_import

pytestmark = pytest.mark.browser


def test_moving_readings_in_and_out(
    cara_page: Page, live_server: LiveServer, cara: User, tmp_path: Path
) -> None:
    """A file goes in through the preview and the same comes out."""
    entry = {
        "date": "2026-01-05",
        "period": "morning",
        "systolic": 121,
        "diastolic": 79,
        "pulse": 61,
    }
    file = tmp_path / "pressure-data.json"
    file.write_text(json.dumps({"measurements": [entry]}), "utf-8")
    cara_page.set_viewport_size({"width": 375, "height": 800})
    cara_page.goto(live_server.url)
    cara_page.get_by_role("link", name="Data").click()
    cara_page.get_by_label("File").set_input_files(file)
    cara_page.get_by_role("button", name="Preview").click()
    expect(cara_page.get_by_text("1 new reading")).to_be_visible()
    assert not Reading.objects.filter(user=cara).exists()
    cara_page.get_by_role("button", name="Import").click()
    expect(cara_page.locator(".notice")).to_contain_text("1 added")
    assert Reading.objects.get(user=cara).date == date(2026, 1, 5)

    cara_page.get_by_role("link", name="Data").click()
    assert cara_page.evaluate(
        "document.documentElement.scrollWidth <= window.innerWidth"
    )
    with cara_page.expect_download() as download:
        cara_page.get_by_role("link", name="Download").click()
    exported = json.loads(download.value.path().read_text("utf-8"))
    assert exported["measurements"] == [
        {**entry, "measured_at": "2026-01-05T08:00:00+01:00"}
    ]


def test_a_correction_shows_both_values_on_a_phone(
    cara_page: Page, live_server: LiveServer, cara: User, tmp_path: Path
) -> None:
    """Old and new have to be visible at once to be compared."""
    entry = {
        "date": "2025-09-24",
        "period": "morning",
        "systolic": 121,
        "diastolic": 79,
        "pulse": 61,
    }
    run_import(cara, [entry])
    file = tmp_path / "pressure-data.json"
    file.write_text(json.dumps({"measurements": [{**entry, "pulse": 71}]}), "utf-8")
    cara_page.set_viewport_size({"width": 375, "height": 800})
    cara_page.goto(f"{live_server.url}/data/")
    cara_page.get_by_label("File").set_input_files(file)
    cara_page.get_by_role("button", name="Preview").click()
    expect(cara_page.get_by_text("121/79, 71")).to_be_visible()
    assert cara_page.evaluate(
        """() => {
            const wrap = document.querySelector(".table-wrap");
            return wrap.scrollWidth <= wrap.clientWidth;
        }"""
    )
