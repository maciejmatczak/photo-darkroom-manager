"""The window: starts the server, shows the page, stops the server.

Promises: the server lives exactly as long as the window. Closing it during a
run asks first, through the server (``RunningServer.closing``): the page shows
the question, and closing a second time means yes, so a page that does not
answer cannot keep the window. The program ends when the window has closed,
after the file a run is on. The server asks the window for a folder
(``RunningServer.folders``) and gets the system's folder dialog. The browser
engine runs in private mode, so it keeps no profile: pywebview gives it a
temporary folder and deletes it when the window closes.
"""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

import structlog
import webview

from photo_darkroom_manager.core import configure_logging
from photo_darkroom_manager.server import RunningServer, start_server
from photo_darkroom_manager.server.folder_chooser import AskForFolder

__all__ = ["main"]

log = structlog.get_logger(__name__)


def main() -> None:
    """Show the window until the user closes it."""
    _give_output_somewhere_to_go()
    configure_logging(console_level="WARNING")
    try:
        _show_window()
    except Exception:
        # Without a console, the log is the only place left to say why.
        log.exception("window_failed")
        raise


def _show_window() -> None:
    server = start_server()
    try:
        window = webview.create_window(
            "Darkroom",
            server.opening_address,
            width=1200,
            height=800,
            min_size=(640, 480),
        )
        assert window is not None  # None only once the loop has started
        _ask_before_closing(window, server)
        server.folders.ask_with = _folder_dialog(window)
        webview.start(private_mode=True)
    finally:
        server.stop()


def _ask_before_closing(window: webview.Window, server: RunningServer) -> None:
    """Let the server's question decide whether *window* may close."""
    minimized = threading.Event()
    window.events.minimized += minimized.set
    window.events.restored += minimized.clear

    def closing() -> bool:
        """``False`` keeps the window open; pywebview reads it so."""
        close = server.closing.window_wants_to_close()
        if not close and minimized.is_set():
            window.restore()  # or the question would not be seen
        return close

    window.events.closing += closing
    server.closing.close_window = window.destroy


def _folder_dialog(window: webview.Window) -> AskForFolder:
    """The system's folder dialog, owned by *window*."""

    def ask(start: Path | None) -> str | None:
        chosen = window.create_file_dialog(
            webview.FileDialog.FOLDER, directory=str(start) if start else ""
        )
        return str(chosen[0]) if chosen else None

    return ask


def _give_output_somewhere_to_go() -> None:
    """A program started without a console has no stdout or stderr at all, and
    a library that writes to one would fail."""
    # Kept open for as long as the program runs.
    nowhere = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    sys.stdout = sys.stdout or nowhere
    sys.stderr = sys.stderr or nowhere


if __name__ == "__main__":
    main()
