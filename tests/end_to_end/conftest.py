"""A real server on a real core over temporary folders, driven in a browser.

The browser is one that is already installed, Edge, Chrome or Chromium, so
nothing is downloaded; ``DARKROOM_BROWSER`` names another Playwright channel.
The page must be built. The transfer is the real one, held back when a test
says so.

Run with ``uv run pytest tests/end_to_end``.
"""

from __future__ import annotations

import os
import shutil
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import (
    Browser,
    Page,
    Playwright,
    expect,
    sync_playwright,
)

from photo_darkroom_manager.core import Core, Settings, open_core
from photo_darkroom_manager.core.adapters import builtin_transfer
from photo_darkroom_manager.core.compose.app_folders import HOME_VARIABLE
from photo_darkroom_manager.server import BUILT_PAGE, RunningServer, start_server

WALK = "2026/2026-10 Walk"
CAMERA = f"{WALK}/Camera"
NAME = "2026-10 Walk"
WAIT_MS = 10_000
INSTALLED = ("msedge", "chrome")
"""The Playwright channels to look for, in this order."""


class Gate:
    """Holds the transfer back after a number of files, until opened."""

    def __init__(self) -> None:
        self._turn = threading.Condition()
        self._allowed: int | None = None
        self._moved = 0

    def hold_after(self, files: int) -> None:
        with self._turn:
            self._allowed, self._moved = files, 0

    def open(self) -> None:
        with self._turn:
            self._allowed = None
            self._turn.notify_all()

    def wait_for_turn(self) -> None:
        with self._turn:
            assert self._turn.wait_for(
                lambda: self._allowed is None or self._moved < self._allowed,
                timeout=30,
            )
            self._moved += 1


@pytest.fixture(autouse=True)
def _isolate_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Never the user's settings, logs or run lock."""
    monkeypatch.setenv(HOME_VARIABLE, str(tmp_path / "home"))


@pytest.fixture
def gate(monkeypatch: pytest.MonkeyPatch) -> Iterator[Gate]:
    gate = Gate()
    move = builtin_transfer._make

    def held_back(*args):
        gate.wait_for_turn()
        return move(*args)

    monkeypatch.setattr(builtin_transfer, "_make", held_back)
    yield gate
    gate.open()


@pytest.fixture
def darkroom(tmp_path: Path) -> Path:
    for name in ("darkroom", "showroom", "archive"):
        (tmp_path / name).mkdir()
    return tmp_path / "darkroom"


@pytest.fixture
def camera(darkroom: Path) -> Path:
    camera = darkroom / CAMERA
    camera.mkdir(parents=True)
    for number in range(1, 6):
        (camera / f"IMG_{number}.jpg").write_text(f"photo {number}")
    return camera


@pytest.fixture
def settings(tmp_path: Path, darkroom: Path) -> Settings:
    return Settings(darkroom, tmp_path / "showroom", tmp_path / "archive")


@pytest.fixture
def core(tmp_path: Path, settings: Settings) -> Core:
    """The core that ``server`` serves, set up on the temporary areas."""
    core = open_core(tmp_path / "config")
    core.settings.store(settings)
    return core


@pytest.fixture
def server(core: Core, request: pytest.FixtureRequest) -> Iterator[RunningServer]:
    # The server reads the darkroom as it starts: a test's photos come first.
    for photos in ("camera", "lake", "many"):
        if photos in request.fixturenames:
            request.getfixturevalue(photos)
    built = (BUILT_PAGE / "index.html").is_file()
    assert built, "build the page first: npm run build (see dev/README.md)"
    running = start_server(core)
    yield running
    running.stop()


@pytest.fixture(scope="session")
def playwright() -> Iterator[Playwright]:
    """One for the whole session: a process can run only one."""
    with sync_playwright() as playwright:
        yield playwright


@pytest.fixture(scope="session")
def browser(playwright: Playwright) -> Iterator[Browser]:
    asked = os.environ.get("DARKROOM_BROWSER")
    choices: list[tuple[str | None, str | None]]
    choices = [(name, None) for name in ([asked] if asked else INSTALLED)]
    # Linux distributions package Chromium, for which Playwright has no channel.
    if not asked and (chromium := shutil.which("chromium")):
        choices.append((None, chromium))
    failures = []
    for channel, program in choices:
        try:
            browser = playwright.chromium.launch(
                channel=channel, executable_path=program
            )
        except Exception as error:
            failures.append(f"{channel or program}: {error}")
        else:
            break
    else:
        pytest.fail("no installed browser: " + "; ".join(failures))
    yield browser
    browser.close()


@pytest.fixture
def page(browser: Browser, server: RunningServer) -> Iterator[Page]:
    expect.set_options(timeout=WAIT_MS)
    context = browser.new_context()
    page = context.new_page()
    page.set_default_timeout(WAIT_MS)
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(server.opening_address)
    yield page
    context.close()
    assert not errors
