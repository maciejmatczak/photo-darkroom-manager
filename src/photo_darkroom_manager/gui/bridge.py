"""The window's side of the talk between it and its page, by pywebview's means.

Owns what the page may ask of its window, and how it is told of news: the
functions of ``window.pywebview.api`` and the event on closing. The page's side
is ``page/server/window.ts``.

Promises: the page gets these functions and no more: ``choose_folder``,
``closing_state`` and ``answer_closing``. They are handed to the window one by
one, not as a ``js_api`` object: pywebview looks a call up as a path of
attribute names on that object, so the page could reach whatever the object
leads to. The event says only that the closing state changed; the page reads
it. Sending it never waits: pywebview runs the window's ``closing`` handlers on
the window's own thread, where running JavaScript would deadlock, and a page
that does not answer would block the sender for good.

May import: ``closing``, ``folder_chooser``, structlog.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any, Protocol

import structlog

from photo_darkroom_manager.gui.closing import Closing, ClosingState
from photo_darkroom_manager.gui.folder_chooser import FolderChooser

__all__ = ["CLOSING_EVENT", "PageWindow", "announce_closing", "expose"]

log = structlog.get_logger(__name__)

CLOSING_EVENT = "darkroom:closing"


class PageWindow(Protocol):
    """What the bridge needs of pywebview's window."""

    def expose(self, *functions: Callable[..., Any]) -> None: ...

    def run_js(self, script: str) -> Any: ...


def expose(window: PageWindow, closing: Closing, folders: FolderChooser) -> None:
    """Give *window*'s page its functions; pywebview calls each on a thread of
    its own."""

    def choose_folder(text: str) -> str | None:
        return folders.choose(str(text))

    def closing_state() -> ClosingState:
        return closing.state

    def answer_closing(answer: str) -> ClosingState:
        if answer == "keep":
            closing.keep_running()
        elif answer == "stop":
            closing.stop_and_close()
        return closing.state

    window.expose(choose_folder, closing_state, answer_closing)


def announce_closing(window: PageWindow) -> None:
    """Tell *window*'s page that the closing state changed, without waiting."""

    def send() -> None:
        try:
            window.run_js(f'window.dispatchEvent(new Event("{CLOSING_EVENT}"))')
        except Exception:
            log.exception("closing_not_announced")

    threading.Thread(target=send, name="darkroom-announcing", daemon=True).start()
