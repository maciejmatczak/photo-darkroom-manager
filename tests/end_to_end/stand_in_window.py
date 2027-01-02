"""Stands in for pywebview's window around a page in the browser.

The page gets ``window.pywebview.api`` once it has loaded, as in the real
window, with the real bridge, closing question and folder chooser behind it.
Only the dialog itself and the window are made up. What the window would run in
the page is fetched by the page, as Playwright is not to be called from the
threads it comes from.
"""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from playwright.sync_api import Page

from photo_darkroom_manager.core import Jobs
from photo_darkroom_manager.gui import bridge
from photo_darkroom_manager.gui.closing import Closing
from photo_darkroom_manager.gui.folder_chooser import FolderChooser

_PAGE_SIDE = """
addEventListener("load", () => {
  const api = {};
  for (const name of %s) api[name] = (...args) => window[`window_${name}`](...args);
  window.pywebview = { api };
  setInterval(async () => {
    for (const script of await window.window_scripts()) (0, eval)(script);
  }, 50);
  dispatchEvent(new CustomEvent("pywebviewready"));
});
"""


class StandInWindow:
    """A window around *page*, loaded again so that it has it.

    Attributes:
        closed: Set once the window has closed.
    """

    def __init__(
        self,
        page: Page,
        jobs: Jobs,
        pick: Callable[[Path | None], str | None] = lambda start: None,
    ) -> None:
        self._page = page
        self._scripts: list[str] = []
        self.closed = threading.Event()
        self._closing = Closing(
            jobs, self.closed.set, lambda: bridge.announce_closing(self)
        )
        bridge.expose(self, self._closing, FolderChooser(pick))
        page.reload()

    def expose(self, *functions: Any) -> None:
        for function in functions:
            self._page.expose_function(f"window_{function.__name__}", function)
        self._page.expose_function("window_scripts", self._take_scripts)
        names = json.dumps([function.__name__ for function in functions])
        self._page.add_init_script(_PAGE_SIDE % names)

    def run_js(self, script: str) -> None:
        self._scripts.append(script)

    def close(self) -> None:
        """What the window's close button does."""
        if self._closing.window_wants_to_close():
            self.closed.set()

    def _take_scripts(self) -> list[str]:
        taken = self._scripts[:]
        del self._scripts[: len(taken)]
        return taken
