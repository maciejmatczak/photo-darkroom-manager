"""Reading the darkroom, seen in a browser: albums that appear by themselves,
a slow archive, and a new tree arriving under what the user is doing."""

import re
import threading
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from photo_darkroom_manager.core.application.showroom_and_archive import (
    ShowroomAndArchive,
)

from .conftest import NAME

LAKE = "2026-11 Lake"


def button(page: Page, action: str, batch: str = NAME):
    """An action's button on the row of a batch."""
    return page.get_by_role("button", name=f"{action} of {batch}", exact=True)


def tidy(page: Page, batch: str):
    """The Tidy button on the row of a batch's only device."""
    return page.get_by_role("button", name=re.compile(f"^Tidy {batch} . Camera"))


def refresh(page: Page):
    return page.get_by_role("button", name="Refresh")


@pytest.fixture
def slow_archive(monkeypatch: pytest.MonkeyPatch):
    """The archive answers only when the test says so."""
    may_answer = threading.Event()
    look = ShowroomAndArchive.archive_folders

    def held(self, folders):
        assert may_answer.wait(60)
        return look(self, folders)

    monkeypatch.setattr(ShowroomAndArchive, "archive_folders", held)
    yield may_answer
    may_answer.set()


@pytest.fixture
def lake(camera: Path, darkroom: Path) -> Path:
    """A second batch."""
    lake = darkroom / "2026" / LAKE / "Camera"
    lake.mkdir(parents=True)
    (lake / "l.jpg").write_text("a photo of the lake")
    return lake


@pytest.fixture
def many(camera: Path, darkroom: Path) -> None:
    """Batches enough to scroll."""
    for number in range(40):
        folder = darkroom / "2025" / f"2025-01-{number % 28 + 1:02} Day {number}"
        (folder / "Camera").mkdir(parents=True)


def test_an_album_appears_lit_after_publishing(page: Page, camera: Path) -> None:
    (camera / "PUBLISH").mkdir()
    (camera / "PUBLISH" / "edit.jpg").write_text("an edit")
    refresh(page).click()
    album = button(page, "Open album")
    expect(album).to_have_attribute("data-tooltip", "No album yet")
    expect(album).to_have_attribute("aria-disabled", "true")

    page.get_by_role("button", name=re.compile(f"^Publish {NAME} . Camera")).click()
    page.get_by_role("button", name="Publish 1 file", exact=True).click()

    expect(album).to_have_attribute("data-tooltip", "Open album")
    expect(album).not_to_have_attribute("aria-disabled", "true")


def test_a_slow_archive_leaves_its_buttons_looking(
    slow_archive: threading.Event, page: Page, camera: Path
) -> None:
    archive = button(page, "Open archive folder")
    expect(button(page, "Open album")).to_have_attribute("data-tooltip", "No album yet")
    expect(archive).to_have_attribute("data-tooltip", "Looking in the archive…")
    expect(archive).to_have_attribute("aria-disabled", "true")

    tidy(page, NAME).click()
    page.get_by_role("button", name="Tidy 5 photos (5 files)").click()
    expect(page.get_by_role("region", name="Run")).to_contain_text("5 photos tidied")
    (camera / "late.jpg").write_text("late")
    refresh(page).click()
    expect(tidy(page, NAME)).to_contain_text("1")
    expect(refresh(page)).to_be_visible()  # the reading ended, the look has not
    expect(archive).to_have_attribute("data-tooltip", "Looking in the archive…")

    slow_archive.set()

    expect(archive).to_have_attribute("data-tooltip", "Nothing archived yet")


def test_a_new_tree_keeps_scroll_open_folders_search_and_focus(
    page: Page, camera: Path, many: None
) -> None:
    folders = page.get_by_role("button", name=f"Folders in {NAME}")
    page.get_by_role("button", name="Close all").click()
    for year in ("2025", "2026"):
        page.get_by_role("button", name=f"Folders in {year}", exact=True).click()
    folders.click()
    expect(folders).to_have_attribute("aria-expanded", "true")
    search = page.get_by_role("searchbox", name="Find a batch or device")
    search.fill("20")
    typed_in = page.get_by_role("button", name=NAME, exact=True)
    page.evaluate("window.scrollTo(0, 500)")
    page.wait_for_function("window.scrollY > 300")
    typed_in.evaluate("name => name.focus({ preventScroll: true })")
    before = page.evaluate("window.scrollY")

    (camera / "IMG_6.jpg").write_text("photo 6")
    # As another window would: nothing is clicked here.
    page.evaluate(
        """() => fetch("/api/darkroom/refresh", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ path: "" }),
        })"""
    )

    expect(tidy(page, NAME)).to_contain_text("6")
    assert page.evaluate("window.scrollY") == before
    expect(typed_in).to_be_focused()
    expect(search).to_have_value("20")
    expect(folders).to_have_attribute("aria-expanded", "true")

    (camera / "IMG_7.jpg").write_text("photo 7")
    refresh(page).click()

    expect(tidy(page, NAME)).to_contain_text("7")
    expect(search).to_have_value("20")
    expect(folders).to_have_attribute("aria-expanded", "true")


def test_refresh_on_a_batch_s_page_reads_that_batch_only(
    page: Page, camera: Path, lake: Path
) -> None:
    expect(tidy(page, LAKE)).to_contain_text("1")
    page.get_by_role("button", name=NAME, exact=True).click()
    (camera / "IMG_6.jpg").write_text("photo 6")
    (lake / "m.jpg").write_text("another of the lake")

    refresh(page).click()
    expect(tidy(page, NAME)).to_contain_text("6")
    page.get_by_role("button", name="Darkroom", exact=True).click()

    expect(tidy(page, LAKE)).to_contain_text("1")
    refresh(page).click()
    expect(tidy(page, LAKE)).to_contain_text("2")
