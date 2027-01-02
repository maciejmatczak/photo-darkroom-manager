"""A folder that cannot be read, seen in a browser: never empty, on the first
reading and after it was known, until it can be read again."""

import errno
import os
import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from .conftest import CAMERA

LAKE = "2026/2026-11 Lake"
REASON = f"{LAKE} cannot be read: no permission"


@pytest.fixture
def denied(monkeypatch: pytest.MonkeyPatch) -> Iterator[set[Path]]:
    """The folders put in it cannot be listed, on every system."""
    denied: set[Path] = set()
    scandir = os.scandir

    def refusing(path="."):
        if isinstance(path, str | os.PathLike) and Path(path) in denied:
            raise PermissionError(errno.EACCES, "Permission denied", str(path))
        return scandir(path)

    monkeypatch.setattr(os, "scandir", refusing)
    yield denied
    denied.clear()


@pytest.fixture
def lake(camera: Path, darkroom: Path) -> Path:
    """A second batch, with two photos."""
    lake = darkroom / LAKE / "Camera"
    lake.mkdir(parents=True)
    for name in ("l.jpg", "m.jpg"):
        (lake / name).write_text(name)
    return lake.parent


def row(page: Page, path: str):
    return page.locator(f'[data-folder="{path}"]')


def above(page: Page):
    """The totals and filters above the tree."""
    return page.locator("section").first


def refresh(page: Page) -> None:
    page.get_by_role("button", name="Refresh").click()


def lake_button(page: Page, action: str):
    return row(page, LAKE).get_by_role("button", name=re.compile(f"^{action} "))


@pytest.fixture
def shut_from_the_start(denied: set[Path], lake: Path) -> None:
    denied.add(lake)


def test_one_never_read_is_a_dash_with_the_reason(
    shut_from_the_start: None, page: Page
) -> None:
    devices = page.get_by_role("group", name="Devices to show")
    expect(devices.get_by_role("button", name="All devices")).to_have_attribute(
        "aria-pressed", "true"
    )
    unknown = row(page, LAKE).get_by_role("img", name="photos not known")
    expect(unknown).to_have_text("–")
    unknown.hover()
    expect(page.get_by_role("tooltip")).to_have_text(f"photos. {REASON}")
    expect(above(page)).to_contain_text("5? photos")
    expect(row(page, CAMERA).get_by_role("img", name="5 photos")).to_have_text("5")
    for action in ("Tidy", "Publish"):
        button = row(page, LAKE).get_by_role("button", name=f"{action} 2026-11 Lake")
        expect(button).not_to_have_attribute("aria-disabled", "true")
        expect(button).to_have_text(action)

    row(page, LAKE).get_by_role("button", name="Publish 2026-11 Lake").click()
    expect(
        page.get_by_text(re.compile("cannot be read: no permission"))
    ).to_be_visible()


def test_the_page_of_one_never_read(shut_from_the_start: None, page: Page) -> None:
    page.get_by_role("button", name="2026-11 Lake", exact=True).click()

    expect(page.get_by_text(f"Not known: {REASON}")).to_be_visible()
    shown = page.locator("main:visible")
    expect(shown.get_by_text("–", exact=True)).to_have_count(3)
    expect(page.get_by_text("There is no folder here.")).to_have_count(0)


def test_a_devices_view_keeps_a_batch_that_may_have_it(
    shut_from_the_start: None, page: Page
) -> None:
    devices = page.get_by_role("group", name="Devices to show")
    devices.get_by_role("button", name="Camera", exact=True).click()

    expect(row(page, CAMERA)).to_be_visible()
    expect(row(page, LAKE)).to_be_visible()
    names = row(page, LAKE).get_by_role(
        "button", name=re.compile("^(Tidy|Publish|Archive) ")
    )
    expect(names).to_have_count(0)
    expect(page.get_by_text("without Camera")).to_have_count(0)


def test_one_that_was_known_keeps_its_numbers_until_it_is_back(
    lake: Path, denied: set[Path], page: Page
) -> None:
    photos = row(page, LAKE).get_by_role("img", name="2 photos", exact=True)
    expect(photos).to_be_visible()

    denied.add(lake)
    refresh(page)

    marked = row(page, LAKE).get_by_role("img", name="2 photos, not all known")
    expect(marked).to_have_text("2?")
    marked.hover()
    expect(page.get_by_role("tooltip")).to_have_text(f"photos. {REASON}")
    expect(above(page)).to_contain_text("7? photos")
    camera = row(page, CAMERA).get_by_role("img", name="5 photos", exact=True)
    expect(camera).to_be_visible()

    denied.clear()
    refresh(page)

    expect(photos).to_have_text("2")
    expect(above(page)).to_contain_text("7 photos")


def test_a_darkroom_that_cannot_be_read_keeps_the_tree(
    denied: set[Path], darkroom: Path, camera: Path, page: Page
) -> None:
    expect(row(page, CAMERA)).to_be_visible()
    denied.add(darkroom)
    refresh(page)

    told = f"the darkroom folder {darkroom} cannot be read: no permission"
    expect(page.get_by_text(told)).to_be_visible()
    expect(row(page, CAMERA)).to_be_visible()
