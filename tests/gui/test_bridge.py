"""What the page gets of its window, and how it is told of news."""

import threading
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any, cast

import pytest

from photo_darkroom_manager.gui import bridge
from photo_darkroom_manager.gui.closing import Closing
from photo_darkroom_manager.gui.folder_chooser import FolderChooser


class Window:
    def __init__(self) -> None:
        self.functions: dict[str, Callable[..., Any]] = {}

    def expose(self, *functions: Any) -> None:
        self.functions |= {function.__name__: function for function in functions}

    def run_js(self, script: str) -> None:
        raise NotImplementedError


def asked_closing() -> Any:
    """Records what is asked of it; a run is going on."""
    closing = SimpleNamespace(state="asking", asked=[])
    closing.keep_running = lambda: closing.asked.append("keep")
    closing.stop_and_close = lambda: closing.asked.append("stop")
    return closing


@pytest.fixture
def window() -> Window:
    return Window()


def test_the_page_gets_these_functions_and_no_more(window: Window) -> None:
    bridge.expose(window, asked_closing(), FolderChooser(lambda start: None))

    assert sorted(window.functions) == [
        "answer_closing",
        "choose_folder",
        "closing_state",
    ]


def test_the_functions_answer_the_page(window: Window) -> None:
    closing = asked_closing()
    bridge.expose(window, closing, FolderChooser(lambda start: "/picked"))

    assert window.functions["choose_folder"]("") == "/picked"
    assert window.functions["closing_state"]() == "asking"
    for answer in ("keep", "stop", "anything else"):
        assert window.functions["answer_closing"](answer) == "asking"
    assert closing.asked == ["keep", "stop"]


def test_telling_the_page_never_waits_for_it() -> None:
    sent: list[str] = []
    started, answer = threading.Event(), threading.Event()

    class Hanging(Window):
        def run_js(self, script: str) -> None:
            sent.append(script)
            started.set()
            answer.wait(30)

    bridge.announce_closing(Hanging())  # returns though the page does not answer

    assert started.wait(10)
    assert bridge.CLOSING_EVENT in sent[0]
    answer.set()


def test_a_window_that_cannot_be_told_is_no_error(window: Window) -> None:
    failed = threading.Event()

    class Gone(Window):
        def run_js(self, script: str) -> None:
            failed.set()
            raise RuntimeError("the window is gone")

    bridge.announce_closing(Gone())

    assert failed.wait(10)


def test_the_real_closing_fits_the_bridge(window: Window) -> None:
    jobs = cast(Any, SimpleNamespace(current=lambda: None))
    closing = Closing(jobs, lambda: None)
    bridge.expose(window, closing, FolderChooser(lambda start: None))

    assert window.functions["answer_closing"]("stop") == "no"
