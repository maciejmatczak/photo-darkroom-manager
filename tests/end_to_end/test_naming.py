"""New batch and rename in a browser: for a known and a new device, a bad date
put right, a taken name, and renames from the tree and a batch's page."""

import re
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

from .conftest import NAME, WALK


def row(page: Page, name: str):
    """The batch's name in the tree."""
    return page.get_by_role("button", name=name, exact=True)


def dialog(page: Page):
    return page.get_by_role("dialog")


def tidy_button(page: Page, device: str):
    """Each device of the batch has one, in the tree and on the batch's page."""
    return page.get_by_role("button", name=re.compile(f"^Tidy {NAME} . {device}"))


def contents(folder: Path) -> list[str]:
    """What every file below *folder* holds, wherever it is now."""
    return sorted(p.read_text() for p in folder.rglob("*") if p.is_file())


@pytest.fixture(autouse=True)
def read_again(page: Page, camera: Path) -> None:
    page.get_by_role("button", name="Refresh").click()
    expect(row(page, NAME)).to_be_visible()


def open_new_batch(page: Page) -> None:
    page.get_by_role("button", name="New batch", exact=True).click()


def test_a_batch_for_a_known_device(page: Page, darkroom: Path) -> None:
    open_new_batch(page)
    expect(page.get_by_label("Title, if you like")).to_be_focused()
    page.get_by_label("Date").fill("2026-13")
    expect(page.get_by_label("Date")).to_have_attribute("aria-invalid", "true")
    expect(dialog(page).get_by_text("The month must be 01 to 12")).to_be_visible()

    page.get_by_label("Date").fill("2026-10")
    page.get_by_label("Title, if you like").fill("walk")
    expect(dialog(page).get_by_text("This batch has Camera already")).to_be_visible()

    page.get_by_label("Title, if you like").fill("Forest")
    page.get_by_label("Title, if you like").press("Enter")

    new = "2026-10 Forest"
    expect(page.get_by_role("heading", name=new)).to_be_visible()
    expect(dialog(page)).to_be_hidden()
    assert (darkroom / "2026" / new / "Camera" / "PUBLISH").is_dir()
    page.get_by_role("button", name="Darkroom", exact=True).click()
    expect(row(page, new)).to_be_focused()


def test_a_batch_that_exists_gets_the_other_device(page: Page, darkroom: Path) -> None:
    (darkroom / "2026" / "2026-09 Lake" / "Phone").mkdir(parents=True)
    before = contents(darkroom)
    page.get_by_role("button", name="Refresh").click()
    expect(row(page, "2026-09 Lake")).to_be_visible()

    open_new_batch(page)
    dialog(page).get_by_role("checkbox", name="Phone").check()
    page.get_by_label("Date").fill("2026-10")
    page.get_by_label("Title, if you like").fill("Walk")
    expect(dialog(page).get_by_text("Phone is added to it")).to_be_visible()
    expect(dialog(page).get_by_role("heading", name="Add devices")).to_be_visible()
    page.get_by_label("Title, if you like").press("Enter")

    expect(dialog(page)).to_be_hidden()
    expect(row(page, NAME)).to_be_focused()
    expect(tidy_button(page, "Phone")).to_be_visible()
    expect(page.get_by_role("region", name="Run")).to_contain_text("Phone added to")
    assert (darkroom / WALK / "Phone" / "PUBLISH").is_dir()
    assert contents(darkroom) == before


def test_a_batch_for_a_new_device(page: Page, darkroom: Path) -> None:
    open_new_batch(page)
    page.get_by_role("button", name="Another").click()
    page.get_by_label("New device's name").fill("Drone")
    page.get_by_label("Date").fill("2026-11")
    expect(dialog(page).get_by_text("makes a new device, Drone")).to_be_visible()
    dialog(page).get_by_role("checkbox", name="Camera").uncheck()
    expect(dialog(page).get_by_text("2026/2026-11/Camera")).to_be_hidden()

    page.get_by_role("button", name="Create batch").dblclick()

    expect(page.get_by_role("heading", name="2026-11")).to_be_visible()
    assert (darkroom / "2026" / "2026-11" / "Drone" / "PUBLISH").is_dir()
    expect(page.get_by_role("region", name="Run")).to_contain_text("2026-11 created")


def test_rename_from_the_page_stays_on_the_batch(page: Page, darkroom: Path) -> None:
    before = contents(darkroom)
    row(page, NAME).click()
    page.get_by_role("button", name=f"Rename {NAME}").click()
    expect(page.get_by_text("This is the name the batch has.")).to_be_visible()
    expect(page.get_by_label("Title, if you like")).to_have_value("Walk")

    page.get_by_label("Title, if you like").fill("")
    page.get_by_role("button", name="Rename", exact=True).click()

    expect(page.get_by_role("heading", name="2026-10")).to_be_visible()
    expect(page.get_by_text("This batch is no longer there")).to_be_hidden()
    assert not (darkroom / WALK).exists()
    assert contents(darkroom) == before


def test_rename_into_another_year_shows_the_row(page: Page, darkroom: Path) -> None:
    before = contents(darkroom)
    page.get_by_role("button", name=re.compile(f"^Rename {NAME}")).click()
    page.get_by_label("Date").fill("2027-01-02")

    page.get_by_role("button", name="Rename", exact=True).press("Enter")

    new = "2027-01-02 Walk"
    expect(row(page, new)).to_be_focused()
    expect(row(page, NAME)).to_be_hidden()
    assert (darkroom / "2027" / new / "Camera").is_dir()
    assert contents(darkroom) == before


def test_a_filter_that_hides_the_new_name_is_cleared(page: Page) -> None:
    page.get_by_label("Find a batch or device").fill("walk")
    page.get_by_role("button", name=re.compile(f"^Rename {NAME}")).click()
    page.get_by_label("Title, if you like").fill("Lake")
    page.get_by_role("button", name="Rename", exact=True).click()

    expect(row(page, "2026-10 Lake")).to_be_focused()
    expect(page.get_by_label("Find a batch or device")).to_have_value("")
    expect(page.get_by_role("region", name="Run")).to_contain_text("filter was cleared")


def test_escape_and_mouse_back_leave_only_the_dialog(page: Page) -> None:
    row(page, NAME).click()
    rename = page.get_by_role("button", name=f"Rename {NAME}")

    rename.click()
    expect(dialog(page)).to_be_visible()
    page.keyboard.press("Escape")
    expect(dialog(page)).to_be_hidden()
    expect(rename).to_be_focused()

    rename.click()
    expect(dialog(page)).to_be_visible()
    devtools = page.context.new_cdp_session(page)
    for kind in ("mousePressed", "mouseReleased"):
        devtools.send(
            "Input.dispatchMouseEvent",
            {"type": kind, "x": 5, "y": 5, "button": "back", "clickCount": 1},
        )

    expect(dialog(page)).to_be_hidden()
    expect(page.get_by_role("heading", name=NAME)).to_be_visible()


def test_a_batch_for_three_devices_in_one_go(page: Page, darkroom: Path) -> None:
    open_settings_and_name_devices(page, "Camera, Phone, Drone")
    open_new_batch(page)
    expect(dialog(page).get_by_role("checkbox", name="Camera")).to_be_checked()
    dialog(page).get_by_role("checkbox", name="Phone").check()
    dialog(page).get_by_role("checkbox", name="Drone").check()
    page.get_by_label("Title, if you like").fill("Forest")
    page.get_by_label("Date").fill("2026-11")
    expect(dialog(page).get_by_text("2026/2026-11 Forest/Drone")).to_be_visible()

    page.get_by_role("button", name="Create batch").click()

    expect(page.get_by_role("heading", name="2026-11 Forest")).to_be_visible()
    made = darkroom / "2026" / "2026-11 Forest"
    assert sorted(p.name for p in made.iterdir()) == ["Camera", "Drone", "Phone"]


def test_devices_are_added_from_the_list_of_batches(page: Page, darkroom: Path) -> None:
    (darkroom / "2025" / "2025-12-24 Christmas" / "Phone").mkdir(parents=True)
    page.get_by_role("button", name="Refresh").click()
    expect(row(page, "2025-12-24 Christmas")).to_be_visible()
    open_new_batch(page)
    dialog(page).get_by_role("button", name="Existing").click()
    names = dialog(page).get_by_role("listitem")
    expect(names).to_have_text([re.compile(NAME), re.compile("Christmas")])
    page.get_by_label("Find a batch", exact=True).fill("walk")
    expect(names).to_have_count(1)
    names.get_by_role("button").click()

    camera = dialog(page).get_by_role("checkbox", name="Camera")
    expect(camera).to_be_checked()
    expect(camera).to_be_disabled()
    phone = dialog(page).get_by_role("checkbox", name="Phone")
    expect(phone).to_be_focused()
    expect(dialog(page).get_by_text("Choose a device to add")).to_be_visible()
    phone.check()
    dialog(page).get_by_role("button", name="Add Phone").click()

    expect(dialog(page)).to_be_hidden()
    expect(tidy_button(page, "Phone")).to_be_visible()
    assert (darkroom / WALK / "Phone" / "PUBLISH").is_dir()


@pytest.mark.parametrize("on_its_page", [False, True])
def test_a_device_is_added_with_the_batchs_own_button(
    page: Page, darkroom: Path, on_its_page: bool
) -> None:
    before = contents(darkroom)
    if on_its_page:
        row(page, NAME).click()
    page.get_by_role("button", name=f"Add device {NAME}", exact=True).click()
    expect(dialog(page).get_by_text(NAME, exact=True)).to_be_visible()
    dialog(page).get_by_role("button", name="Another").click()
    page.get_by_label("New device's name").fill("Drone")
    dialog(page).get_by_role("button", name="Add Drone").click()

    expect(dialog(page)).to_be_hidden()
    expect(tidy_button(page, "Drone")).to_be_visible()
    expect(page.get_by_role("heading", name=NAME)).to_have_count(int(on_its_page))
    expect(page.get_by_role("region", name="Run")).to_contain_text("Drone added to")
    assert contents(darkroom) == before


def open_settings_and_name_devices(page: Page, names: str) -> None:
    page.get_by_role("button", name="Settings", exact=True).click()
    page.get_by_role("textbox", name="Your devices").fill(names)
    page.get_by_role("button", name="Save", exact=True).click()
    expect(row(page, NAME)).to_be_visible()


def test_a_batch_that_is_gone_gets_no_device(page: Page, darkroom: Path) -> None:
    page.get_by_role("button", name=f"Add device {NAME}", exact=True).click()
    expect(dialog(page)).to_be_visible()
    (darkroom / WALK).rename(darkroom / "2026" / "moved")
    dialog(page).get_by_role("button", name="Another").click()
    page.get_by_label("New device's name").fill("Drone")

    expect(dialog(page).get_by_text("No such folder")).to_be_visible()
    expect(dialog(page).get_by_role("heading", name="Add devices")).to_be_visible()
    assert not (darkroom / WALK).exists()
