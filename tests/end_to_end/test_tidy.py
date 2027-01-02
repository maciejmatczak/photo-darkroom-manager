"""Tidying in a browser: to the end, with a clash, stopped, checked for long,
reloaded, and watched in two tabs."""

import asyncio
import re
import threading
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from photo_darkroom_manager.core.domain.tidy_recipe import TidyRecipe
from photo_darkroom_manager.server import RunningServer
from photo_darkroom_manager.server.events import Events

from .conftest import NAME, Gate


def tidy_button(page: Page):
    """The Tidy button on the row of the batch's only device."""
    return page.get_by_role("button", name=re.compile(f"^Tidy {NAME} . Camera"))


def contents(folder: Path) -> list[str]:
    """What every file below *folder* holds, wherever it is now."""
    return sorted(p.read_text() for p in folder.rglob("*") if p.is_file())


def test_tidy_to_the_end(page: Page, camera: Path) -> None:
    before = contents(camera)
    tidy_button(page).click()
    page.get_by_role("button", name="Tidy 5 photos (5 files)").click()

    bar = page.get_by_role("region", name="Run")
    expect(bar).to_contain_text("5 photos tidied")
    expect(page.get_by_role("heading", name=f"Tidy {NAME} / Camera?")).to_be_hidden()
    expect(tidy_button(page)).to_have_attribute("aria-disabled", "true")
    assert sorted(p.name for p in (camera / "PHOTOS").iterdir())[0] == "IMG_1.jpg"
    assert contents(camera) == before
    bar.get_by_role("button", name="Show report").click()
    expect(page.get_by_text("moved into PHOTOS and VIDEOS")).to_be_visible()
    page.get_by_role("button", name="Back to the darkroom").click()
    expect(bar).to_be_hidden()


def test_a_clash_is_skipped(page: Page, camera: Path) -> None:
    (camera / "PHOTOS").mkdir()
    (camera / "PHOTOS" / "IMG_2.jpg").write_text("another photo")
    before = contents(camera)
    page.get_by_role("button", name="Refresh").click()

    tidy_button(page).click()
    expect(page.get_by_text("PHOTOS/IMG_2.jpg is already there")).to_be_visible()
    expect(page.get_by_role("radio")).to_be_checked()
    page.get_by_role("button", name="Tidy 4 photos (4 files)").click()

    expect(page.get_by_text("1 photo or video left where it was")).to_be_visible()
    assert (camera / "IMG_2.jpg").read_text() == "photo 2"
    assert contents(camera) == before


def test_stop_in_the_middle_then_tidy_the_rest(
    page: Page, camera: Path, gate: Gate
) -> None:
    before = contents(camera)
    gate.hold_after(2)
    tidy_button(page).click()
    page.get_by_role("button", name="Tidy 5 photos (5 files)").click()
    expect(page.get_by_text("2 of 5 files").first).to_be_visible()

    page.get_by_role("button", name="Stop after this file").click()
    expect(page.get_by_role("button", name="Stopping after")).to_be_visible()
    gate.open()

    expect(page.get_by_role("heading", name="Stopped: 3 photos tidied")).to_be_visible()
    expect(page.get_by_text("2 files not reached, as you stopped it")).to_be_visible()
    page.get_by_role("button", name="Back to the darkroom").click()
    tidy_button(page).click()
    page.get_by_role("button", name="Tidy 2 photos (2 files)").click()
    expect(page.get_by_role("region", name="Run")).to_contain_text("2 photos tidied")
    assert contents(camera) == before


def test_a_reload_during_a_run(page: Page, camera: Path, gate: Gate) -> None:
    gate.hold_after(1)
    tidy_button(page).click()
    page.get_by_role("button", name="Tidy 5 photos (5 files)").click()
    expect(page.get_by_text("1 of 5 files").first).to_be_visible()

    page.reload()

    bar = page.get_by_role("region", name="Run")
    expect(bar).to_contain_text("1 of 5 files")
    expect(tidy_button(page)).to_have_attribute("aria-disabled", "true")
    gate.open()
    expect(bar).to_contain_text("5 photos tidied")
    expect(tidy_button(page)).to_have_attribute("aria-disabled", "true")
    assert len(list((camera / "PHOTOS").iterdir())) == 5


HOLD_START_ANSWER = """() => {
    const ask = window.fetch;
    window.fetch = async (...request) => {
        const url = new URL(request[0].url ?? request[0], location.href);
        const answer = await ask(...request);
        if (url.pathname === "/api/jobs")
            await new Promise((go) => (window.letAnswerThrough = go));
        return answer;
    };
}"""


def test_a_run_over_before_its_start_is_answered_leaves_the_run_screen(
    page: Page, camera: Path
) -> None:
    tidy_button(page).click()
    page.evaluate(HOLD_START_ANSWER)
    page.get_by_role("button", name="Tidy 5 photos (5 files)").click()
    bar = page.get_by_role("region", name="Run")
    expect(bar).to_contain_text("5 photos tidied")

    page.evaluate("letAnswerThrough()")

    expect(page.get_by_role("button", name="Refresh")).to_be_visible()
    expect(bar).to_contain_text("5 photos tidied")


class Check:
    """Keeps the checking of the files from ending while held."""

    def __init__(self) -> None:
        self.held = False
        self.may_end = threading.Event()


@pytest.fixture
def check(monkeypatch: pytest.MonkeyPatch) -> Iterator[Check]:
    check = Check()
    plan = TidyRecipe.plan

    def slow(recipe, path):
        if check.held:
            assert check.may_end.wait(30)
        return plan(recipe, path)

    monkeypatch.setattr(TidyRecipe, "plan", slow)
    yield check
    check.may_end.set()


def test_a_slow_check_is_shown_and_can_be_stopped(
    page: Page, camera: Path, check: Check
) -> None:
    before = sorted(camera.iterdir())
    tidy_button(page).click()
    go = page.get_by_role("button", name="Tidy 5 photos (5 files)")
    expect(go).to_be_visible()
    check.held = True
    go.click()

    expect(page.get_by_text("Checking the files…").first).to_be_visible()
    page.get_by_role("button", name="Stop", exact=True).click()
    expect(page.get_by_role("button", name="Stopping…")).to_be_visible()
    check.may_end.set()

    expect(page.get_by_role("region", name="Run")).to_contain_text(
        f"Tidy of {NAME} / Camera stopped. Nothing was changed."
    )
    expect(page.get_by_role("button", name="Refresh")).to_be_visible()
    assert sorted(camera.iterdir()) == before


def test_two_tabs_see_one_run_and_each_puts_it_away(
    page: Page, camera: Path, gate: Gate, server: RunningServer
) -> None:
    other = page.context.new_page()
    errors: list[str] = []
    other.on("pageerror", lambda error: errors.append(str(error)))
    other.goto(server.address)
    expect(tidy_button(other)).to_be_visible()
    gate.hold_after(2)

    tidy_button(page).click()
    page.get_by_role("button", name="Tidy 5 photos (5 files)").click()

    bar = page.get_by_role("region", name="Run")
    other_bar = other.get_by_role("region", name="Run")
    expect(other_bar).to_contain_text("2 of 5 files")
    expect(tidy_button(other)).to_have_attribute("aria-disabled", "true")
    gate.open()
    expect(bar).to_contain_text("5 photos tidied")
    expect(other_bar).to_contain_text("5 photos tidied")
    # The other tab took the tree again: nothing is left to tidy there.
    expect(tidy_button(other)).to_have_attribute("aria-disabled", "true")

    bar.get_by_role("button", name="Close").click()
    expect(bar).to_be_hidden()
    expect(other_bar).to_contain_text("5 photos tidied")
    page.reload()
    expect(tidy_button(page)).to_be_visible()
    expect(bar).to_be_hidden()
    assert not errors


@pytest.fixture
def cut(monkeypatch: pytest.MonkeyPatch) -> threading.Event:
    """Once set, every open stream of news ends, as when the server is lost."""
    cut = threading.Event()
    stream = Events.stream

    def until_cut(events: Events) -> AsyncIterator[bytes]:
        lines = stream(events)

        async def some() -> AsyncIterator[bytes]:
            following = asyncio.ensure_future(anext(lines, None))
            while not cut.is_set():
                if following.done():
                    if (line := following.result()) is None:
                        return
                    yield line
                    following = asyncio.ensure_future(anext(lines, None))
                await asyncio.sleep(0.02)
            following.cancel()

        return some()

    monkeypatch.setattr(Events, "stream", until_cut)
    return cut


def test_what_happened_while_the_server_was_lost_is_read_again(
    cut: threading.Event, page: Page, camera: Path, gate: Gate
) -> None:
    gate.hold_after(2)
    tidy_button(page).click()
    page.get_by_role("button", name="Tidy 5 photos (5 files)").click()
    page.get_by_role("button", name="Back").click()
    bar = page.get_by_role("region", name="Run")
    expect(bar).to_contain_text("2 of 5 files")

    lost = threading.Event()
    # Connecting again fails until the run is over.
    page.route(
        "**/api/events",
        lambda route: route.abort() if lost.is_set() else route.continue_(),
    )
    lost.set()
    with page.expect_event("requestfailed", lambda r: "/api/events" in r.url):
        cut.set()
    gate.open()
    while any(camera.glob("*.jpg")):
        page.wait_for_timeout(50)
    page.wait_for_timeout(300)
    expect(bar).to_contain_text("2 of 5 files")

    cut.clear()
    lost.clear()
    expect(bar).to_contain_text("5 photos tidied")
    expect(tidy_button(page)).to_have_attribute("aria-disabled", "true")
