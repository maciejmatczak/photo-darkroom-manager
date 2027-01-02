"""The window: opens the core, starts the server, shows the page, stops the
server.

Promises: the server lives exactly as long as the window. Closing it during a
run asks first (``closing``): the page shows the question, and closing a second
time means yes, so a page that does not answer cannot keep the window. The
program ends when the window has closed, after the file a run is on. The page
asks its window for a folder, and gets the system's folder dialog
(``bridge``). The browser engine runs in private mode, so it keeps no profile:
pywebview gives it a temporary folder and deletes it when the window closes.

A window that cannot start says why in a system message box, as it has no
console: a program started from a shortcut would otherwise just not appear. On
Windows without the WebView2 Runtime pywebview would open a blank window on the
old Internet Explorer engine, so that counts as not starting.
"""

from __future__ import annotations

import ctypes
import os
import sys
import threading
from pathlib import Path

import structlog
import webview
from webview.guilib import initialize as load_window_library

from photo_darkroom_manager.core import configure_logging, open_core
from photo_darkroom_manager.gui import bridge
from photo_darkroom_manager.gui.closing import Closing, WatchedJobs
from photo_darkroom_manager.gui.folder_chooser import AskForFolder, FolderChooser
from photo_darkroom_manager.server import start_server

__all__ = ["main"]

log = structlog.get_logger(__name__)

_WEBVIEW2_ADDRESS = "https://developer.microsoft.com/microsoft-edge/webview2/"
_ERROR_ICON = 0x10


def main() -> None:
    """Show the window until the user closes it."""
    _give_output_somewhere_to_go()
    log_file = None
    try:
        log_file = configure_logging(console_level="WARNING")
        _require_webview2()
        _show_window()
    except Exception as error:
        # Without a log file there is nowhere to log to: logging would fail too,
        # as the program has no console.
        if log_file:
            log.exception("window_failed")
        _say_why_it_failed(error, log_file)
        raise


def _require_webview2() -> None:
    """On Windows, fail rather than show a page the old engine cannot draw."""
    if sys.platform != "win32":
        return
    if load_window_library().renderer != "edgechromium":
        raise RuntimeError(
            "The Microsoft Edge WebView2 Runtime is not installed. Get it from "
            f"{_WEBVIEW2_ADDRESS} and start Darkroom again."
        )


def _say_why_it_failed(error: Exception, log_file: Path | None) -> None:
    """Show *error* to the user; *log_file* holds the details, if there is one."""
    message = f"Darkroom stopped because of an error.\n\n{error}"
    if log_file:
        message += f"\n\nDetails are in {log_file}"
    if sys.platform == "win32":
        ctypes.windll.user32.MessageBoxW(None, message, "Darkroom", _ERROR_ICON)
    else:
        print(message, file=sys.stderr)


def _show_window() -> None:
    core = open_core()
    server = start_server(core)
    try:
        window = webview.create_window(
            "Darkroom",
            server.opening_address,
            width=1200,
            height=800,
            min_size=(640, 480),
        )
        assert window is not None  # None only once the loop has started
        _serve_the_page(window, core.jobs)
        webview.start(private_mode=True)
    finally:
        server.stop()


def _serve_the_page(window: webview.Window, jobs: WatchedJobs) -> None:
    """Give *window*'s page what only the window can do, and let the question on
    closing decide whether the window may close."""
    closing = Closing(jobs, window.destroy, lambda: bridge.announce_closing(window))
    bridge.expose(window, closing, FolderChooser(_folder_dialog(window)))

    minimized = threading.Event()
    window.events.minimized += minimized.set
    window.events.restored += minimized.clear

    def on_closing() -> bool:
        """``False`` keeps the window open; pywebview reads it so."""
        close = closing.window_wants_to_close()
        if not close and minimized.is_set():
            window.restore()  # or the question would not be seen
        return close

    window.events.closing += on_closing


def _folder_dialog(window: webview.Window) -> AskForFolder:
    """The system's folder dialog, owned by *window*."""

    def ask(start: Path | None) -> str | None:
        chosen = window.create_file_dialog(
            webview.FileDialog.FOLDER, directory=str(start) if start else ""
        )
        # Cancelled: ``None``, or with Qt an empty name.
        return str(chosen[0]) if chosen and chosen[0] else None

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
