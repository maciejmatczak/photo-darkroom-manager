# End-to-end tests

They drive the built page in a real browser, against a real server and core on
temporary folders. Build the page first, then from the repository root:

```bash
uv run pytest tests/end_to_end
```

They use an installed Edge, Chrome or Chromium, so nothing is downloaded; set
`DARKROOM_BROWSER` to another Playwright channel. Plain `uv run pytest` leaves
them out and needs no browser.

What needs a window, closing and the folder dialog, runs there behind
`stand_in_window.py`: a stand-in for pywebview around the real page, with the
real bridge and closing question.

## The real window, unseen

Never open the app's window to check it: it would take the focus of whoever is
working on the computer. `tests/end_to_end/hidden_window.py` starts it on a
Windows desktop that is never shown, where it renders as usual, and drives its
page over the browser engine's debugging connection. Its tests,
`tests/end_to_end/test_window.py`, open the window, leave a batch with the
mouse's back button, close it, also during a run (answered, and closed twice),
check what the window gives its page, and start it so that it fails.
They are skipped off Windows; GitHub's end-to-end job runs them on its Windows.
There the window is shown (`DARKROOM_SHOW_WINDOW=1`), where nobody is looking:
GitHub runs everything as administrator, and then WebView2 [does not work on a
hidden desktop](https://github.com/MicrosoftEdge/WebView2Feedback/issues/2005).
Never set that yourself, nor run these tests as administrator.

To look at it by hand, give it a home folder of its own (`config/`, `logs/` and
`data/`; see [Development](README.md#development-runs-are-isolated)) on
throwaway folders. It writes a light and a dark screenshot and closes the
window:

```bash
uv run python -m tests.end_to_end.hidden_window --home DIR --shots SHOTS
```

Set that home up with `PHOTO_DARKROOM_MANAGER_HOME=DIR uv run darkroom config
set …`; `--width 640` takes the narrow window, and `--program PATH` starts an
installed `darkroom-gui.exe` instead of the checkout's. To click around, write a
few lines of Python that use `hidden_window`, whose `page` is a Playwright page:

```python
from pathlib import Path

from playwright.sync_api import sync_playwright

from tests.end_to_end.hidden_window import hidden_window

with sync_playwright() as playwright:
    with hidden_window(playwright, Path("DIR")) as app:
        app.page.get_by_role("button", name="Refresh").click()
        app.page.screenshot(path="tree.png")
        app.close_window()  # as the window's close button would
```

Run it from the repository root, with `python -m` or with the root on
`PYTHONPATH`.
