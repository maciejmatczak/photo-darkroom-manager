"""Publishing and archiving in a browser: a clash left and replaced, a batch
archived from its own page, and an archive stopped and then finished."""

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from .conftest import CAMERA, NAME, Gate

MINE = "the edit in PUBLISH"
THEIRS = "what the album holds"


def contents(root: Path) -> list[str]:
    """What every file of the three areas holds, wherever it is now."""
    return sorted(
        p.read_text()
        for area in ("darkroom", "showroom", "archive")
        for p in (root / area).rglob("*")
        if p.is_file()
    )


def row_button(page: Page, action: str):
    """An action's button on the row of the batch's only device."""
    return page.get_by_role("button", name=re.compile(f"^{action} {NAME} . Camera"))


@pytest.fixture
def clash(camera: Path, tmp_path: Path) -> Path:
    """One file waiting in PUBLISH whose name is taken in the album."""
    (camera / "PUBLISH").mkdir()
    (camera / "PUBLISH" / "edit.jpg").write_text(MINE)
    (camera / "PUBLISH" / "other.jpg").write_text("a second edit")
    album = tmp_path / "showroom" / "2026" / NAME
    album.mkdir(parents=True)
    (album / "edit.jpg").write_text(THEIRS)
    return album


def test_a_publish_clash_is_left(
    page: Page, tmp_path: Path, camera: Path, clash: Path
) -> None:
    before = contents(tmp_path)
    page.get_by_role("button", name="Refresh").click()

    row_button(page, "Publish").click()
    expect(page.get_by_text("In the album now", exact=True)).to_be_visible()
    expect(page.get_by_role("radio").first).to_be_checked()
    page.get_by_role("button", name="Publish 1 file", exact=True).click()

    expect(page.get_by_text("1 file left in PUBLISH")).to_be_visible()
    assert (clash / "edit.jpg").read_text() == THEIRS
    assert (camera / "PUBLISH" / "edit.jpg").read_text() == MINE
    assert contents(tmp_path) == before


def test_a_publish_clash_is_replaced(
    page: Page, tmp_path: Path, camera: Path, clash: Path
) -> None:
    before = contents(tmp_path)
    page.get_by_role("button", name="Refresh").click()

    row_button(page, "Publish").click()
    page.get_by_role("radio").nth(1).check()
    page.get_by_role("button", name="Publish 1 file, replace 1").click()

    bar = page.get_by_role("region", name="Run")
    expect(bar).to_contain_text("1 file published, 1 replaced")
    assert (clash / "edit.jpg").read_text() == MINE
    assert not list((camera / "PUBLISH").glob("*"))
    before.remove(THEIRS)
    assert contents(tmp_path) == before


def test_a_batch_is_archived_from_its_page(
    page: Page, tmp_path: Path, darkroom: Path, camera: Path
) -> None:
    (camera.parent / "Phone").mkdir()
    (camera.parent / "Phone" / "p.jpg").write_text("a phone photo")
    before = contents(tmp_path)
    page.get_by_role("button", name="Refresh").click()

    page.get_by_role("button", name=NAME, exact=True).click()
    page.get_by_role("button", name=f"Archive {NAME}", exact=True).click()
    expect(page.get_by_text("The folders of Camera, Phone move")).to_be_visible()
    page.get_by_role("button", name="Archive 6 files").click()

    expect(page.get_by_role("region", name="Run")).to_contain_text("6 files archived")
    expect(page.get_by_role("button", name="New batch", exact=True)).to_be_visible()
    expect(page.get_by_text("This batch is no longer there")).to_be_hidden()
    expect(page.get_by_role("button", name=NAME, exact=True)).to_be_hidden()
    assert list(darkroom.iterdir()) == []
    assert contents(tmp_path) == before


def test_one_device_is_archived_and_the_page_stays_on_the_batch(
    page: Page, tmp_path: Path, camera: Path
) -> None:
    phone = camera.parent / "Phone"
    phone.mkdir()
    (phone / "p.jpg").write_text("a phone photo")
    before = contents(tmp_path)
    page.get_by_role("button", name="Refresh").click()

    page.get_by_role("button", name=NAME, exact=True).click()
    row_button(page, "Archive").click()
    page.get_by_role("button", name="Archive 5 files").click()

    expect(page.get_by_role("region", name="Run")).to_contain_text("5 files archived")
    expect(page.get_by_role("heading", name=NAME)).to_be_visible()
    assert [p.name for p in camera.parent.iterdir()] == ["Phone"]
    assert contents(tmp_path) == before


def test_a_batchs_clash_opens_from_the_device_it_is_in(
    page: Page, camera: Path, clash: Path
) -> None:
    (camera.parent / "Phone" / "PUBLISH").mkdir(parents=True)
    (camera.parent / "Phone" / "PUBLISH" / "phone.jpg").write_text("from the phone")
    page.get_by_role("button", name="Refresh").click()

    page.get_by_role("button", name=re.compile(f"^Publish {NAME},")).click()

    expect(page.get_by_text("PUBLISH of Camera, Phone")).to_be_visible()
    expect(page.get_by_text("Camera/PUBLISH/edit.jpg").first).to_be_visible()
    page.get_by_role("button", name="Publish 2 files", exact=True).click()
    expect(page.get_by_text("1 file left in PUBLISH")).to_be_visible()
    assert sorted(p.name for p in clash.iterdir()) == [
        "edit.jpg",
        "other.jpg",
        "phone.jpg",
    ]
    assert (clash / "edit.jpg").read_text() == THEIRS


def test_an_archive_is_stopped_and_finished_later(
    page: Page, tmp_path: Path, darkroom: Path, camera: Path, gate: Gate
) -> None:
    before = contents(tmp_path)
    gate.hold_after(2)
    row_button(page, "Archive").click()
    page.get_by_role("button", name="Archive 5 files").click()
    expect(page.get_by_text("2 of 5 files").first).to_be_visible()
    expect(page.get_by_text("Moving: IMG_3.jpg")).to_be_visible()

    page.get_by_role("button", name="Stop after this file").click()
    expect(page.get_by_role("button", name="Stopping after")).to_be_visible()
    gate.open()

    expect(
        page.get_by_role("heading", name="Stopped: 3 files archived")
    ).to_be_visible()
    page.get_by_role("button", name="Back to the darkroom").click()
    row_button(page, "Archive").click()
    page.get_by_role("button", name="Archive 2 files").click()
    expect(page.get_by_role("region", name="Run")).to_contain_text("2 files archived")
    assert not (darkroom / CAMERA).exists()
    assert contents(tmp_path) == before
