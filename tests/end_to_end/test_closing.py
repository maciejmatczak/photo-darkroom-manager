"""Closing the window during a run, on the real page and the real question; the
window itself is stood in for."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from photo_darkroom_manager.core import Core

from .conftest import NAME, Gate
from .stand_in_window import StandInWindow


@pytest.fixture
def window(page: Page, core: Core, gate: Gate, camera: Path) -> StandInWindow:
    """The page in a window, with a tidy held after two of five files."""
    gate.hold_after(2)
    window = StandInWindow(page, core.jobs)
    page.get_by_role("button", name=re.compile(f"^Tidy {NAME} . Camera")).click()
    page.get_by_role("button", name="Tidy 5 photos (5 files)").click()
    expect(page.get_by_text("2 of 5 files").first).to_be_visible()
    return window


def test_keep_running_goes_on_and_stop_and_close_ends(
    page: Page, window: StandInWindow, gate: Gate, camera: Path
) -> None:
    question = page.get_by_role("dialog")

    window.close()
    expect(question).to_contain_text("Tidy is at 2 of 5")
    question.get_by_role("button", name="Keep running").click()
    expect(question).to_have_count(0)

    window.close()
    question.get_by_role("button", name="Stop and close").click()
    expect(question).to_contain_text("Stopping after")
    assert not window.closed.is_set()
    gate.open()

    assert window.closed.wait(10)
    assert len(list((camera / "PHOTOS").iterdir())) == 3
    assert len(list(camera.glob("*.jpg"))) == 2


def test_the_question_is_there_again_after_a_reload(
    page: Page, window: StandInWindow
) -> None:
    window.close()
    expect(page.get_by_role("dialog")).to_be_visible()

    page.reload()

    expect(page.get_by_role("dialog")).to_contain_text("Tidy is at 2 of 5")


def test_the_question_goes_when_the_run_ends(
    page: Page, window: StandInWindow, gate: Gate
) -> None:
    window.close()
    expect(page.get_by_role("dialog")).to_be_visible()

    gate.open()

    expect(page.get_by_role("dialog")).to_have_count(0)
    assert not window.closed.is_set()


def test_the_window_stays_open_and_shows_a_file_that_failed(
    page: Page, window: StandInWindow, gate: Gate, camera: Path
) -> None:
    window.close()
    page.get_by_role("button", name="Stop and close").click()
    expect(page.get_by_role("dialog")).to_contain_text("Stopping after")
    # Gone from under the run while its move waits: the third file fails.
    min(camera.glob("*.jpg")).unlink()
    gate.open()

    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(page.get_by_role("heading", name="Could not be moved")).to_be_visible()
    assert not window.closed.is_set()
