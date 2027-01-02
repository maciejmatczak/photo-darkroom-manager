"""The settings screen in a browser: the first set up, one bad value among good
ones, another darkroom, a command taken away, and leaving with typed text."""

import re
from collections.abc import Iterator
from pathlib import Path

import pytest
import yaml
from playwright.sync_api import Page, expect

from photo_darkroom_manager.core import Core, open_core
from photo_darkroom_manager.server import BUILT_PAGE, RunningServer, start_server

from .conftest import NAME
from .stand_in_window import StandInWindow


@pytest.fixture
def config(tmp_path: Path) -> Path:
    return tmp_path / "config" / "config.yaml"


@pytest.fixture
def stored() -> dict[str, object] | None:
    """What the settings file holds when the app starts; ``None``: no file.

    ``@dark``, ``@show`` and ``@arch`` stand for the temporary folders.
    """
    return None


@pytest.fixture
def core(config: Path) -> Core:
    return open_core(config.parent)


@pytest.fixture
def server(
    tmp_path: Path,
    darkroom: Path,
    config: Path,
    stored: dict[str, object] | None,
    request: pytest.FixtureRequest,
    core: Core,
) -> Iterator[RunningServer]:
    assert (BUILT_PAGE / "index.html").is_file(), "build the page first"
    if "camera" in request.fixturenames:  # read as the server starts
        request.getfixturevalue("camera")
    if stored is not None:
        folders = {
            "@dark": darkroom,
            "@show": tmp_path / "showroom",
            "@arch": tmp_path / "archive",
        }
        data = {k: str(folders.get(str(v), v)) for k, v in stored.items()}
        config.parent.mkdir()
        config.write_text(yaml.safe_dump(data), encoding="utf-8")
    running = start_server(core)
    yield running
    running.stop()


def field(page: Page, name: str):
    return page.get_by_role("textbox", name=name, exact=True)


def save(page: Page) -> None:
    page.get_by_role("button", name="Save", exact=True).click()


def row(page: Page):
    return page.get_by_role("button", name=NAME, exact=True)


def open_settings(page: Page) -> None:
    page.get_by_role("button", name="Settings", exact=True).click()
    expect(page.get_by_role("heading", name="Settings", exact=True)).to_be_visible()


def settings_in(config: Path) -> dict[str, object]:
    return yaml.safe_load(config.read_text(encoding="utf-8"))


SET_UP = {
    "darkroom": "@dark",
    "showroom": "@show",
    "archive": "@arch",
    "cull_command": 'cull "{folder}"',
}


def test_the_first_set_up_leads_to_the_tree(
    page: Page, tmp_path: Path, darkroom: Path, camera: Path, config: Path
) -> None:
    expect(page.get_by_role("heading", name="Set up Darkroom")).to_be_visible()
    expect(page.get_by_role("button", name="Back")).to_have_count(0)
    expect(page.get_by_role("button", name="Cancel")).to_have_count(0)
    expect(page.get_by_role("button", name="Choose")).to_have_count(0)
    expect(field(page, "Darkroom")).to_be_focused()
    expect(page.get_by_role("alert")).to_have_count(0)

    save(page)

    expect(page.get_by_role("alert")).to_have_count(3)
    expect(field(page, "Darkroom")).to_be_focused()
    assert not config.exists()

    field(page, "Darkroom").fill(f'"{darkroom}"')
    field(page, "Showroom").fill(str(tmp_path / "not there yet"))
    field(page, "Archive").fill(str(tmp_path / "archive"))
    expect(page.get_by_text("not there now")).to_be_visible()
    expect(page.get_by_role("alert")).to_have_count(0)
    field(page, "Archive").press("Enter")

    expect(row(page)).to_be_visible()
    line = page.get_by_role("region", name="Run")
    expect(line).to_contain_text("Settings saved. 1 warning: Showroom:")
    assert settings_in(config)["darkroom"] == str(darkroom)


@pytest.mark.parametrize(
    "stored",
    [
        {
            "darkroom": "@dark",
            "showroom": "relative/folder",
            "archive": "@arch",
            "cull_command": 'cull "{folder}"',
            "edit_command": "edit {nope}",
            "transfer": "rclone",
            "log_level": "DEBUG",
        }
    ],
)
def test_one_bad_value_among_good_ones(
    page: Page, tmp_path: Path, darkroom: Path, camera: Path, config: Path
) -> None:
    expect(page.get_by_role("heading", name="The settings need fixing")).to_be_visible()
    expect(field(page, "Darkroom")).to_have_value(str(darkroom))
    expect(field(page, "Showroom")).to_have_value("relative/folder")
    expect(field(page, "Cull with")).to_have_value('cull "{folder}"')
    expect(field(page, "Showroom")).to_have_attribute("aria-invalid", "true")
    expect(field(page, "Showroom")).to_be_focused()
    expect(page.get_by_text("Unknown placeholder")).to_be_visible()
    expect(page.get_by_text("with rclone")).to_be_visible()

    page.get_by_role("button", name="Use the built-in transfer").click()
    field(page, "Showroom").fill(str(tmp_path / "showroom"))
    save(page)

    expect(row(page)).to_be_visible()
    data = settings_in(config)
    assert "transfer" not in data and data["log_level"] == "DEBUG"
    assert data["edit_command"] == "edit {nope}"


@pytest.mark.parametrize("stored", [SET_UP])
def test_another_darkroom_shows_its_own_tree(
    page: Page, tmp_path: Path, camera: Path
) -> None:
    other = tmp_path / "other"
    (other / "2027" / "2027-01 Snow" / "Phone").mkdir(parents=True)
    page.get_by_role("button", name="Refresh").click()
    page.get_by_label("Find a batch or device").fill("walk")
    row(page).click()
    open_settings(page)

    field(page, "Darkroom").fill(str(other))
    save(page)

    expect(page.get_by_role("button", name="2027-01 Snow", exact=True)).to_be_visible()
    expect(row(page)).to_have_count(0)
    expect(page.get_by_label("Find a batch or device")).to_have_value("")
    expect(page.get_by_role("region", name="Run")).to_contain_text("Settings saved")


@pytest.mark.parametrize("stored", [SET_UP])
def test_without_a_cull_command_there_is_no_cull_button(
    page: Page, camera: Path, config: Path
) -> None:
    page.get_by_role("button", name="Refresh").click()
    cull = page.get_by_role("button", name=f"Cull {NAME}")
    expect(cull).to_be_visible()
    row(page).click()
    expect(page.get_by_role("heading", name=NAME)).to_be_visible()
    page.get_by_role("button", name="Darkroom", exact=True).click()
    open_settings(page)

    field(page, "Cull with").fill("")
    save(page)

    expect(row(page)).to_be_visible()
    expect(cull).to_have_count(0)
    assert "cull_command" not in settings_in(config)


@pytest.mark.parametrize("stored", [SET_UP])
def test_a_wrong_device_is_explained_at_its_field(
    page: Page, camera: Path, config: Path
) -> None:
    open_settings(page)
    devices = field(page, "Your devices")
    expect(devices).to_have_value("")

    devices.fill("Camera, a:b")
    expect(page.get_by_role("alert")).to_contain_text('"a:b" cannot be used')
    save(page)
    expect(devices).to_be_focused()
    expect(devices).to_have_attribute("aria-invalid", "true")
    assert "devices" not in settings_in(config)

    devices.fill("Camera, Phone")
    expect(page.get_by_role("alert")).to_have_count(0)
    save(page)
    expect(page.get_by_role("region", name="Run")).to_contain_text("Settings saved")
    assert settings_in(config)["devices"] == "Camera, Phone"


@pytest.mark.parametrize("stored", [SET_UP])
def test_what_another_tab_saves_shows_but_not_over_typed_text(
    page: Page, camera: Path, server: RunningServer
) -> None:
    other = page.context.new_page()
    errors: list[str] = []
    other.on("pageerror", lambda error: errors.append(str(error)))
    other.goto(server.address)
    open_settings(other)
    expect(field(other, "Your devices")).to_have_value("")

    open_settings(page)
    field(page, "Your devices").fill("Camera")
    save(page)
    expect(field(other, "Your devices")).to_have_value("Camera")

    field(other, "Edit with").fill("typed")
    open_settings(page)
    field(page, "Your devices").fill("Camera, Phone")
    # The other tab reads what is stored again, and leaves its form alone.
    with other.expect_response("**/api/settings"):
        save(page)
    expect(field(other, "Edit with")).to_have_value("typed")
    expect(field(other, "Your devices")).to_have_value("Camera")
    assert not errors


@pytest.mark.parametrize("stored", [SET_UP])
def test_leaving_with_typed_text_asks(page: Page, camera: Path, config: Path) -> None:
    page.get_by_role("button", name="Refresh").click()
    before = config.read_bytes()
    open_settings(page)
    page.keyboard.press("Escape")
    expect(row(page)).to_be_visible()

    open_settings(page)
    bar = page.get_by_role("heading", name="Darkroom", level=1)
    box = bar.bounding_box()
    assert box is not None and box["y"] < 40  # the app's bar is on top
    field(page, "Edit with").fill("typed")
    question = page.get_by_role("dialog", name="Leave without saving?")
    # The key that asks must not answer too.
    page.keyboard.press("Escape")
    expect(question).to_be_visible()
    page.keyboard.press("Escape")
    expect(question).to_be_hidden()
    page.get_by_role("button", name="Back").click()
    expect(question).to_be_visible()
    page.keyboard.press("Escape")
    expect(question).to_be_hidden()
    expect(field(page, "Edit with")).to_have_value("typed")

    devtools = page.context.new_cdp_session(page)
    for kind in ("mousePressed", "mouseReleased"):
        devtools.send(
            "Input.dispatchMouseEvent",
            {"type": kind, "x": 5, "y": 5, "button": "back", "clickCount": 1},
        )
    expect(question).to_be_visible()
    question.get_by_role("button", name="Discard changes").click()

    expect(row(page)).to_be_visible()
    assert config.read_bytes() == before
    expect(page.get_by_role("button", name="Settings", exact=True)).to_be_focused()


@pytest.mark.parametrize("stored", [SET_UP])
def test_the_folder_dialog_fills_its_field(
    page: Page, core: Core, tmp_path: Path, darkroom: Path, camera: Path
) -> None:
    picked = tmp_path / "picked"
    asked: list[Path | None] = []

    def pick(start: Path | None) -> str:
        asked.append(start)
        return str(picked)

    StandInWindow(page, core.jobs, pick)
    page.get_by_role("button", name="Refresh").click()
    open_settings(page)

    page.get_by_role("button", name="Choose the archive folder").click()

    expect(field(page, "Archive")).to_have_value(str(picked))
    assert asked == [tmp_path / "archive"]
    expect(page.get_by_text("not there now")).to_be_visible()


@pytest.mark.parametrize("stored", [SET_UP])
def test_saving_returns_to_the_batch_and_cancel_leaves_nothing(
    page: Page, camera: Path, config: Path
) -> None:
    page.get_by_role("button", name="Refresh").click()
    row(page).click()
    open_settings(page)
    field(page, "Edit with").fill('edit "{folder}"')
    save(page)

    expect(page.get_by_role("heading", name=NAME)).to_be_visible()
    expect(page.get_by_role("button", name=f"Edit {NAME}")).to_be_visible()
    before = config.read_bytes()

    open_settings(page)
    page.get_by_role("button", name="Cancel").click()

    expect(page.get_by_role("heading", name=NAME)).to_be_visible()
    assert config.read_bytes() == before


HOLD_ANSWERS = """() => {
    const ask = window.fetch;
    const held = {};
    window.letThrough = (name) => held[name]();
    const wait = (name) => new Promise((go) => (held[name] = go));
    const waits = { "/api/darkroom/tree": wait("tree") };
    const form = wait("form");
    // The first answer of the settings says how the app is set up, the ones
    // after it fill the form.
    let settingsAsked = 0;
    window.fetch = async (...request) => {
        const url = new URL(request[0].url ?? request[0], location.href);
        const later = url.pathname === "/api/settings" && ++settingsAsked > 1;
        const answer = await ask(...request);
        await (later ? form : waits[url.pathname]);
        return answer;
    };
}"""


@pytest.mark.parametrize("stored", [SET_UP])
def test_settings_asked_for_during_a_refresh_still_open(
    page: Page, camera: Path
) -> None:
    expect(row(page)).to_be_visible()
    page.evaluate(HOLD_ANSWERS)
    refresh = page.get_by_role("button", name="Refresh")
    refresh.click()
    expect(refresh).to_have_count(0)  # it says that it is reading
    page.get_by_role("button", name="Settings", exact=True).click()

    page.evaluate("letThrough('tree')")
    expect(refresh).to_be_visible()
    page.evaluate("letThrough('form')")

    expect(page.get_by_role("heading", name="Settings", exact=True)).to_be_visible()
    expect(field(page, "Darkroom")).to_be_visible()


@pytest.mark.parametrize("stored", [SET_UP])
def test_naming_the_devices_makes_any_other_folder_a_project_folder(
    page: Page, camera: Path, config: Path
) -> None:
    clip = camera.parent / "Resolve" / "Cache" / "clip.mp4"
    clip.parent.mkdir(parents=True)
    clip.write_text("clip")
    page.get_by_role("button", name="Refresh").click()

    def button(action: str, folder: str):
        name = re.compile(f"^{action} {NAME} . {folder}")
        return page.get_by_role("button", name=name)

    expect(button("Tidy", "Resolve")).to_be_visible()

    open_settings(page)
    field(page, "Your devices").fill("Camera")
    save(page)

    # The main device is shown alone now.
    camera_alone = page.get_by_role("button", name="Camera", exact=True)
    expect(camera_alone).to_have_attribute("aria-pressed", "true")
    page.get_by_role("button", name="All devices").click()
    expect(button("Tidy", "Resolve")).to_have_count(0)
    expect(button("Archive", "Resolve")).to_be_visible()
    expect(button("Tidy", "Camera")).to_be_visible()

    page.get_by_role("button", name="New batch", exact=True).click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_role("button", name="Another").click()
    dialog.get_by_role("textbox", name="New device's name").fill("Drone")
    expect(dialog.get_by_text("Drone is added to your devices")).to_be_visible()
    dialog.get_by_role("button", name="Create batch").click()

    expect(dialog).to_be_hidden()
    expect(
        page.get_by_role("button", name=re.compile("^Tidy .* Drone"))
    ).to_be_visible()
    assert settings_in(config)["devices"] == "Camera, Drone"
    assert clip.read_text() == "clip"
