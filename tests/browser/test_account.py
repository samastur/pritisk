import pytest
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from pritisk.accounts.models import ApiToken, User

pytestmark = pytest.mark.browser


def test_signing_in_and_out(page: Page, live_server: LiveServer, cara: User) -> None:
    """With a code, through the real form."""
    page.goto(live_server.url)
    page.get_by_label("Login code").fill(cara.issue_login_code())
    page.keyboard.press("Enter")
    expect(page.get_by_role("heading", name="Add a reading")).to_be_visible()
    page.get_by_role("button", name="Sign out").click()
    expect(page.get_by_role("heading", name="Sign in")).to_be_visible()


def test_a_token_is_revoked_only_after_a_yes(
    cara_page: Page, live_server: LiveServer, cara: User
) -> None:
    """Making one is a click; revoking one asks first."""
    cara_page.goto(f"{live_server.url}/account/")
    cara_page.get_by_label("What will use it?").fill("Watch")
    cara_page.get_by_role("button", name="Create token").click()
    secret = cara_page.locator("#tokens #secret-value")
    expect(secret).to_contain_text(ApiToken.PREFIX)
    expect(secret).to_be_in_viewport()

    cara_page.get_by_role("button", name="Revoke Watch").click()
    dialog = cara_page.locator("#confirm-dialog")
    expect(dialog).to_contain_text("Revoke “Watch”?")
    dialog.get_by_role("button", name="Cancel").click()
    assert ApiToken.objects.filter(user=cara).exists()

    cara_page.get_by_role("button", name="Revoke Watch").click()
    dialog.get_by_role("button", name="Yes, go ahead").click()
    expect(cara_page.get_by_role("status")).to_contain_text("no longer works")
    assert not ApiToken.objects.filter(user=cara).exists()


def test_the_theme_is_remembered(cara_page: Page, live_server: LiveServer) -> None:
    """It applies at once and on the next page."""
    cara_page.goto(f"{live_server.url}/account/")
    cara_page.get_by_label("Theme").select_option("dark")
    root = cara_page.locator("html")
    expect(root).to_have_attribute("data-theme", "dark")
    cara_page.goto(live_server.url)
    expect(root).to_have_attribute("data-theme", "dark")


def test_a_token_can_be_revoked_on_a_phone(
    cara_page: Page, live_server: LiveServer, cara: User
) -> None:
    """The button is on the screen, whatever the font and the name."""
    ApiToken.issue(cara, "Shortcut on my telephone")
    cara_page.set_viewport_size({"width": 375, "height": 800})
    cara_page.goto(f"{live_server.url}/account/")
    cara_page.evaluate("document.body.style.fontFamily = 'Verdana, DejaVu Sans'")
    assert cara_page.evaluate(
        "document.documentElement.scrollWidth <= window.innerWidth"
    )
    assert cara_page.evaluate(
        """() => {
            const wrap = document.querySelector(".table-wrap");
            return wrap.scrollWidth <= wrap.clientWidth;
        }"""
    )


@pytest.mark.parametrize("path", ["/login/", "/nothing-here/"])
@pytest.mark.parametrize("width", [375, 1920])
def test_the_header_lines_up_with_the_card_when_signed_out(
    page: Page, live_server: LiveServer, path: str, width: int
) -> None:
    """The title starts at its left border, the theme ends at its right one."""
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(f"{live_server.url}{path}")
    card = page.locator(".card").bounding_box()
    brand = page.get_by_role("link", name="Pritisk", exact=True).bounding_box()
    theme = page.locator(".control", has=page.get_by_label("Theme")).bounding_box()
    assert card and brand and theme
    assert brand["x"] == pytest.approx(card["x"], abs=1)
    assert theme["x"] + theme["width"] == pytest.approx(
        card["x"] + card["width"], abs=1
    )
    middles = [box["y"] + box["height"] / 2 for box in (brand, theme)]
    assert middles[0] == pytest.approx(middles[1], abs=1)
    assert max(box["y"] + box["height"] for box in (brand, theme)) < card["y"]
