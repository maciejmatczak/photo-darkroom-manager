"""The device filter in a browser: what it shows and hides, and that nothing
done while it is on reaches a device that is hidden."""

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from photo_darkroom_manager.core import Settings
from photo_darkroom_manager.core.domain.device_names import DeviceNames

from .conftest import CAMERA, NAME

WALK = Path("2026") / NAME


@pytest.fixture
def settings(tmp_path: Path, darkroom: Path, camera: Path) -> Settings:
    """Three named devices; the walk also has a phone and a project folder."""
    for folder in ("Phone", "Resolve"):
        (darkroom / WALK / folder).mkdir()
        (darkroom / WALK / folder / "IMG_1.jpg").write_text(f"of {folder}")
    lake = darkroom / "2025" / "2025-08 Lake" / "Phone"
    lake.mkdir(parents=True)
    (lake / "IMG_9.jpg").write_text("the lake")
    return Settings(
        darkroom,
        tmp_path / "showroom",
        tmp_path / "archive",
        devices=DeviceNames("Camera, Phone, Drone"),
    )


def files_in(folder: Path) -> dict[str, str]:
    return {
        p.relative_to(folder).as_posix(): p.read_text()
        for p in folder.rglob("*")
        if p.is_file()
    }


def view(page: Page, device: str) -> None:
    switch = page.get_by_role("group", name="Devices to show")
    switch.get_by_role("button", name=device, exact=True).click()


def batch(page: Page, name: str = NAME):
    return page.get_by_role("button", name=name, exact=True)


def run_bar(page: Page):
    return page.get_by_role("region", name="Run")


def test_it_starts_at_the_main_device_and_hides_the_rest(page: Page) -> None:
    expect(batch(page)).to_be_visible()
    expect(page.get_by_text("1 batch without Camera is hidden.")).to_be_visible()
    tree = page.get_by_role("main")
    expect(tree.get_by_text("Phone")).to_have_count(0)
    expect(tree.get_by_text("Resolve")).to_have_count(0)

    view(page, "Phone")
    expect(batch(page, "2025-08 Lake")).to_be_visible()
    view(page, "Drone")
    expect(page.get_by_text("No batch has Drone yet")).to_be_visible()
    expect(batch(page)).to_have_count(0)
    page.get_by_role("button", name="Show all devices").click()
    expect(tree.get_by_text("Resolve", exact=True)).to_be_visible()


@pytest.mark.parametrize("from_its_page", [False, True])
def test_archiving_leaves_the_hidden_folders_alone(
    page: Page, tmp_path: Path, darkroom: Path, from_its_page: bool
) -> None:
    before = files_in(darkroom)
    of_camera = {k: v for k, v in before.items() if k.startswith(CAMERA)}
    if from_its_page:
        batch(page).click()
        expect(page.get_by_text("Phone and Resolve are hidden")).to_be_visible()
        expect(page.get_by_text("Moves Camera only")).to_be_visible()
    page.get_by_role("button", name=re.compile(f"^Archive {NAME}")).click()
    expect(page.get_by_text("Phone and Resolve stay in the darkroom")).to_be_visible()
    page.get_by_role("button", name="Archive 5 files").click()

    expect(run_bar(page)).to_contain_text("Phone and Resolve stayed in the darkroom")
    # Never the other devices' buttons where Camera's were.
    expect(page.get_by_role("heading", name=NAME)).to_be_hidden()
    expect(page.get_by_text("2 batches without Camera are hidden.")).to_be_visible()
    assert files_in(tmp_path / "archive") == of_camera
    assert files_in(darkroom) == {k: v for k, v in before.items() if k not in of_camera}


def test_tidying_leaves_the_hidden_folders_alone(page: Page, darkroom: Path) -> None:
    page.get_by_role("button", name=re.compile(f"^Tidy {NAME}")).click()
    page.get_by_role("button", name=re.compile("^Tidy 5 photos")).click()

    expect(run_bar(page)).to_contain_text("tidied")
    assert (darkroom / CAMERA / "PHOTOS" / "IMG_1.jpg").is_file()
    assert (darkroom / WALK / "Phone" / "IMG_1.jpg").is_file()
    assert (darkroom / WALK / "Resolve" / "IMG_1.jpg").is_file()


def test_the_batchs_page_can_show_all_devices_for_a_while(page: Page) -> None:
    batch(page).click()
    expect(page.get_by_text("Camera only", exact=True)).to_be_visible()
    page.get_by_role("button", name="Show all devices").click()
    expect(page.get_by_text("Moves the whole batch")).to_be_visible()
    expect(page.get_by_text("Resolve", exact=True)).to_be_visible()
    page.get_by_role("button", name="Show Camera only").click()
    expect(page.get_by_text("Resolve", exact=True)).to_have_count(0)
    page.get_by_role("button", name="Show all devices").click()

    page.keyboard.press("Escape")

    expect(batch(page)).to_be_focused()
    expect(page.get_by_text("1 batch without Camera is hidden.")).to_be_visible()


def test_a_rename_takes_the_hidden_devices_along(page: Page, darkroom: Path) -> None:
    page.get_by_role("button", name=f"Rename {NAME}", exact=True).click()
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_text("Camera, Phone")).to_be_visible()
    page.get_by_label("Title, if you like").fill("Hike")
    dialog.get_by_role("button", name="Rename").click()

    expect(batch(page, "2026-10 Hike")).to_be_focused()
    assert (darkroom / "2026" / "2026-10 Hike" / "Phone" / "IMG_1.jpg").is_file()


def test_what_a_new_batch_starts_with_and_shows(page: Page) -> None:
    view(page, "Phone")
    page.get_by_role("button", name="New batch", exact=True).click()
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_role("checkbox", name="Phone")).to_be_checked()
    expect(dialog.get_by_role("checkbox", name="Camera")).not_to_be_checked()
    dialog.get_by_role("checkbox", name="Phone").uncheck()
    dialog.get_by_role("checkbox", name="Drone").check()
    page.get_by_label("Date").fill("2026-11")
    dialog.get_by_role("button", name="Create batch").click()

    expect(page.get_by_role("heading", name="2026-11")).to_be_visible()
    expect(run_bar(page)).to_contain_text("All devices are shown now")
    page.keyboard.press("Escape")
    expect(batch(page, "2026-11")).to_be_focused()
