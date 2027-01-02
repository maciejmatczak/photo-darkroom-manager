"""The real window, on a desktop nobody sees: it shows the tree, the mouse's
back button leaves a batch, and closing it ends the program, asking first
during a run; a start that fails says so. Windows only."""

import sys

import pytest

if sys.platform != "win32":
    # As tests/conftest.py does: ty reads pytest.skip's signature wrong.
    raise pytest.skip.Exception(
        "the window is checked on a hidden Windows desktop", allow_module_level=True
    )

import re
import time
from pathlib import Path

from playwright.sync_api import Page, Playwright, expect

from photo_darkroom_manager.core import Settings, open_core
from photo_darkroom_manager.gui.closing import SECOND_ASK_AFTER_S

from .conftest import NAME
from .hidden_window import HiddenWindow, hidden_program, hidden_window

ENDS_WITHIN_S = 30


@pytest.fixture
def home(tmp_path: Path, darkroom: Path, camera: Path) -> Path:
    """The app's home folder, set up on the temporary areas."""
    home = tmp_path / "home"
    settings = Settings(darkroom, tmp_path / "showroom", tmp_path / "archive")
    open_core(home / "config").settings.store(settings)
    return home


def wait_for_message(app: HiddenWindow) -> str:
    """The text of the message box the app shows instead of its window."""
    deadline = time.monotonic() + ENDS_WITHIN_S
    while time.monotonic() < deadline:
        if app.window_is_there() and (texts := app.texts()):
            return "\n".join(texts)
        time.sleep(0.1)
    raise AssertionError("no message appeared")


def contents(root: Path) -> list[str]:
    """What every file of the three areas holds, wherever it is now."""
    return sorted(
        p.read_text()
        for area in ("darkroom", "showroom", "archive")
        for p in (root / area).rglob("*")
        if p.is_file()
    )


def press_mouse_back(page: Page) -> None:
    devtools = page.context.new_cdp_session(page)
    for kind in ("mousePressed", "mouseReleased"):
        devtools.send(
            "Input.dispatchMouseEvent",
            {"type": kind, "x": 200, "y": 200, "button": "back", "clickCount": 1},
        )


def test_the_window_shows_the_tree_and_closes(
    playwright: Playwright, home: Path
) -> None:
    with hidden_window(playwright, home) as app:
        expect(app.page.get_by_role("button", name=NAME, exact=True)).to_be_visible()

        app.close_window()

        assert app.exit_code(within_s=ENDS_WITHIN_S) == 0


def test_the_mouse_back_button_leaves_a_batch(
    playwright: Playwright, home: Path
) -> None:
    with hidden_window(playwright, home) as app:
        page = app.page
        page.get_by_role("button", name=NAME, exact=True).click()
        expect(page.get_by_role("heading", name=NAME)).to_be_visible()

        press_mouse_back(page)

        expect(page.get_by_role("heading", name=NAME)).to_be_hidden()
        expect(page.get_by_role("button", name=NAME, exact=True)).to_be_visible()


def test_closing_during_a_run_asks_and_then_stops_between_files(
    playwright: Playwright, tmp_path: Path, home: Path, camera: Path
) -> None:
    before = contents(tmp_path)
    release = tmp_path / "release"
    start = ["tests.end_to_end.held_app", "2", str(release)]
    with hidden_window(playwright, home, start) as app:
        page = app.page
        tidy_camera = re.compile(f"^Tidy {NAME} . Camera")
        page.get_by_role("button", name=tidy_camera).click()
        page.get_by_role("button", name="Tidy 5 photos (5 files)").click()
        expect(page.get_by_text("2 of 5 files").first).to_be_visible()

        app.close_window()

        question = page.get_by_role("dialog")
        expect(question).to_contain_text("Tidy is at 2 of 5")
        assert app.window_is_there() and app.exit_code() is None
        question.get_by_role("button", name="Keep running").click()
        expect(question).to_have_count(0)

        app.close_window()
        question.get_by_role("button", name="Stop and close").click()
        expect(page.get_by_role("dialog")).to_contain_text("Stopping after")
        assert app.exit_code(within_s=1) is None

        release.touch()

        assert app.exit_code(within_s=ENDS_WITHIN_S) == 0
    assert len(list((camera / "PHOTOS").iterdir())) == 3
    assert len(list(camera.glob("*.jpg"))) == 2
    assert contents(tmp_path) == before


def test_closing_twice_stops_the_run_without_an_answer(
    playwright: Playwright, tmp_path: Path, home: Path, camera: Path
) -> None:
    release = tmp_path / "release"
    start = ["tests.end_to_end.held_app", "2", str(release)]
    with hidden_window(playwright, home, start) as app:
        page = app.page
        tidy_camera = re.compile(f"^Tidy {NAME} . Camera")
        page.get_by_role("button", name=tidy_camera).click()
        page.get_by_role("button", name="Tidy 5 photos (5 files)").click()
        expect(page.get_by_text("2 of 5 files").first).to_be_visible()

        app.close_window()
        expect(page.get_by_role("dialog")).to_contain_text("Tidy is at 2 of 5")
        time.sleep(SECOND_ASK_AFTER_S + 0.5)  # or it is the same click
        app.close_window()

        expect(page.get_by_role("dialog")).to_contain_text("Stopping after")
        assert app.exit_code() is None
        release.touch()
        assert app.exit_code(within_s=ENDS_WITHIN_S) == 0
    assert len(list((camera / "PHOTOS").iterdir())) == 3


def test_a_first_start_shows_the_settings_and_then_the_tree(
    playwright: Playwright, tmp_path: Path, darkroom: Path, camera: Path
) -> None:
    with hidden_window(playwright, tmp_path / "new-home") as app:
        page = app.page
        expect(page.get_by_role("heading", name="Set up Darkroom")).to_be_visible()
        # The window gives its page these functions and no more.
        given = page.evaluate("Object.keys(window.pywebview.api).sort()")
        assert given == ["answer_closing", "choose_folder", "closing_state"]
        # The window can show the folder dialog, so the button is there.
        expect(page.get_by_role("button", name="Choose the")).to_have_count(3)

        for name, folder in (
            ("Darkroom", darkroom),
            ("Showroom", tmp_path / "showroom"),
            ("Archive", tmp_path / "archive"),
        ):
            page.get_by_role("textbox", name=name, exact=True).fill(str(folder))
        page.get_by_role("button", name="Save", exact=True).click()

        expect(page.get_by_role("button", name=NAME, exact=True)).to_be_visible()
        app.close_window()
        assert app.exit_code(within_s=ENDS_WITHIN_S) == 0
    assert (tmp_path / "new-home" / "config" / "config.yaml").is_file()


# As an installed app is started: without a console, so without stdout.
PYTHON_WITHOUT_CONSOLE = Path(sys.executable).with_name("pythonw.exe")
START_APP = ["-m", "photo_darkroom_manager.gui.window"]


@pytest.mark.parametrize(
    ("broken", "environment", "told"),
    [
        # Forced onto the old engine, as pywebview falls back to it by itself.
        ("engine", {"PYWEBVIEW_GUI": "mshtml"}, "WebView2"),
        ("home", {}, "home"),
    ],
)
def test_a_start_that_fails_says_why_in_a_message(
    tmp_path: Path, broken: str, environment: dict[str, str], told: str
) -> None:
    home = tmp_path / "home"
    if broken == "home":
        home.write_text("a file stands where the home folder must be made")
    with hidden_program(
        home,
        START_APP,
        program=PYTHON_WITHOUT_CONSOLE,
        environment=environment,
    ) as app:
        message = wait_for_message(app)

        assert told in message
        app.close_window()
        assert app.exit_code(within_s=ENDS_WITHIN_S) == 1
