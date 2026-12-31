"""The window: starts the server, shows the page, stops the server.

Promises: the server lives exactly as long as the window. The browser engine
runs in private mode, so it keeps no profile: pywebview gives it a temporary
folder and deletes it when the window closes.
"""

from __future__ import annotations

import os
import sys

import structlog
import webview

from photo_darkroom_manager.core import configure_logging
from photo_darkroom_manager.server import start_server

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
        webview.create_window(
            "Darkroom",
            server.opening_address,
            width=1200,
            height=800,
            min_size=(640, 480),
        )
        webview.start(private_mode=True)
    finally:
        server.stop()


def _give_output_somewhere_to_go() -> None:
    """A program started without a console has no stdout or stderr at all, and
    a library that writes to one would fail."""
    # Kept open for as long as the program runs.
    nowhere = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    sys.stdout = sys.stdout or nowhere
    sys.stderr = sys.stderr or nowhere


if __name__ == "__main__":
    main()
