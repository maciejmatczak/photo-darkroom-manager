"""The app's real window, started where nobody sees it.

Owns the Windows side of checking the window without showing it: a desktop of
its own that is never switched to, the app started on it, its page reached over
the browser engine's debugging connection, and a close message to the real
window. Windows only.

With ``DARKROOM_SHOW_WINDOW=1`` the app starts on the desktop in use instead,
where everyone sees it. Only GitHub sets it: everything there runs as
administrator, and then WebView2 works on no desktop but that one ("invalid
window handle", MicrosoftEdge/WebView2Feedback issues 2005 and 960).

It starts the app from this checkout, or any program given to it, such as an
installed one.

Promises: nothing appears on the user's screen, takes the focus or opens a
console. The app gets its own home folder (settings, logs, data) and keeps its
temporary files there. Leaving ``hidden_window`` ends the program and
every process it started, and no other: they are held together in a job, which
also ends them if this process dies.

Run it by hand from the repository root to look at the window::

    uv run python -m tests.end_to_end.hidden_window --home DIR --shots DIR

``--program PATH`` starts an installed ``darkroom-gui.exe`` instead.
"""

from __future__ import annotations

import argparse
import contextlib
import ctypes
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from ctypes import wintypes
from pathlib import Path

from playwright.sync_api import Browser, Page, Playwright, sync_playwright

from photo_darkroom_manager.core.compose.app_folders import HOME_VARIABLE

assert sys.platform == "win32", "the hidden window needs Windows desktops"

SHOW_VARIABLE = "DARKROOM_SHOW_WINDOW"

WINDOW_TITLE = "Darkroom"
"""What ``gui/window.py`` calls its window."""

_APP_MODULE = "photo_darkroom_manager.gui.window"
_DRIVEN_APP = "tests.end_to_end.driven_app"
_REPOSITORY = Path(__file__).parents[2]
"""Where the app is started, so it can run a module of ``tests.end_to_end``."""

START_WITHIN_S = 30.0
PAGE_WITHIN_MS = 10_000

_GENERIC_ALL = 0x10000000
_CREATE_SUSPENDED = 0x00000004
_CREATE_UNICODE_ENVIRONMENT = 0x00000400
_CREATE_NO_WINDOW = 0x08000000
_WM_CLOSE = 0x0010
_JOB_EXTENDED_LIMITS = 9
_JOB_KILL_ON_CLOSE = 0x2000
_STILL_ACTIVE = 259
_WAIT_OBJECT_0 = 0


class _StartupInfo(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("lpReserved", wintypes.LPWSTR),
        ("lpDesktop", wintypes.LPWSTR),
        ("lpTitle", wintypes.LPWSTR),
        *((f"dw{i}", wintypes.DWORD) for i in range(8)),
        ("wShowWindow", wintypes.WORD),
        ("cbReserved2", wintypes.WORD),
        ("lpReserved2", ctypes.c_void_p),
        ("hStdInput", wintypes.HANDLE),
        ("hStdOutput", wintypes.HANDLE),
        ("hStdError", wintypes.HANDLE),
    ]


class _ProcessInformation(ctypes.Structure):
    _fields_ = [
        ("hProcess", wintypes.HANDLE),
        ("hThread", wintypes.HANDLE),
        ("dwProcessId", wintypes.DWORD),
        ("dwThreadId", wintypes.DWORD),
    ]


class _BasicLimits(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", wintypes.LARGE_INTEGER),
        ("PerJobUserTimeLimit", wintypes.LARGE_INTEGER),
        ("LimitFlags", wintypes.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wintypes.DWORD),
        ("SchedulingClass", wintypes.DWORD),
    ]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _BasicLimits),
        ("IoInfo", ctypes.c_ulonglong * 6),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


_user32 = ctypes.WinDLL("user32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

_user32.CreateDesktopW.restype = wintypes.HANDLE
_user32.CreateDesktopW.argtypes = [
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    ctypes.c_void_p,
    wintypes.DWORD,
    wintypes.DWORD,
    ctypes.c_void_p,
]
_user32.CloseDesktop.argtypes = [wintypes.HANDLE]
_user32.SetThreadDesktop.argtypes = [wintypes.HANDLE]
_user32.EnumDesktopWindows.argtypes = [
    wintypes.HANDLE,
    _EnumWindowsProc,
    wintypes.LPARAM,
]
_user32.EnumChildWindows.argtypes = [
    wintypes.HWND,
    _EnumWindowsProc,
    wintypes.LPARAM,
]
_user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_user32.IsWindowVisible.argtypes = [wintypes.HWND]
_user32.PostMessageW.argtypes = [
    wintypes.HWND,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
]
_kernel32.CreateJobObjectW.restype = wintypes.HANDLE
_kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
_kernel32.SetInformationJobObject.argtypes = [
    wintypes.HANDLE,
    ctypes.c_int,
    ctypes.c_void_p,
    wintypes.DWORD,
]
_kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
_kernel32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
_kernel32.CreateProcessW.argtypes = [
    wintypes.LPCWSTR,
    wintypes.LPWSTR,
    ctypes.c_void_p,
    ctypes.c_void_p,
    wintypes.BOOL,
    wintypes.DWORD,
    ctypes.c_void_p,
    wintypes.LPCWSTR,
    ctypes.c_void_p,
    ctypes.c_void_p,
]
_kernel32.ResumeThread.argtypes = [wintypes.HANDLE]
_kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_kernel32.GetExitCodeProcess.argtypes = [
    wintypes.HANDLE,
    ctypes.POINTER(wintypes.DWORD),
]
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


def _checked[T](result: T) -> T:
    if not result:
        raise ctypes.WinError(ctypes.get_last_error())
    return result


class HiddenWindow:
    """The app running on a desktop that is not shown; ``hidden_window`` makes it.
    Without a desktop of its own it is on the one in use.

    Attributes:
        page: The page in the window, to drive like any Playwright page.
    """

    page: Page

    def __init__(self, desktop: int | None, process: int) -> None:
        self._desktop = desktop
        self._process = process

    def exit_code(self, within_s: float = 0.0) -> int | None:
        """The program's exit code, ``None`` while it runs after *within_s*."""
        waited = _kernel32.WaitForSingleObject(self._process, int(within_s * 1000))
        if waited != _WAIT_OBJECT_0:
            return None
        code = wintypes.DWORD()
        _checked(_kernel32.GetExitCodeProcess(self._process, ctypes.byref(code)))
        return code.value

    def window_is_there(self) -> bool:
        return self._window() is not None

    def texts(self) -> list[str]:
        """The texts of the window's own controls, as a message box has them."""
        found: list[str] = []

        def look(handle: int, _: int) -> bool:
            text = ctypes.create_unicode_buffer(4096)
            _user32.GetWindowTextW(handle, text, len(text))
            if text.value:
                found.append(text.value)
            return True

        _user32.EnumChildWindows(_checked(self._window()), _EnumWindowsProc(look), 0)
        return found

    def close_window(self) -> None:
        """Send the window what its close button sends."""
        window = _checked(self._window())
        # A message reaches a window only from a thread on its desktop, and a
        # thread with windows of its own cannot move, so a fresh one posts it.
        failures: list[OSError] = []

        def post() -> None:
            try:
                if self._desktop:
                    _checked(_user32.SetThreadDesktop(self._desktop))
                _checked(_user32.PostMessageW(window, _WM_CLOSE, 0, 0))
            except OSError as error:
                failures.append(error)

        thread = threading.Thread(target=post)
        thread.start()
        thread.join()
        if failures:
            raise failures[0]

    def _window(self) -> int | None:
        found: list[int] = []

        def look(handle: int, _: int) -> bool:
            title = ctypes.create_unicode_buffer(256)
            _user32.GetWindowTextW(handle, title, len(title))
            if title.value == WINDOW_TITLE and _user32.IsWindowVisible(handle):
                found.append(handle)
            return True

        # The desktop is the app's own, so no other window can be meant. Without
        # one, Windows looks at the desktop in use.
        _user32.EnumDesktopWindows(self._desktop, _EnumWindowsProc(look), 0)
        return found[0] if found else None


@contextmanager
def hidden_window(
    playwright: Playwright,
    home: Path,
    arguments: list[str] | None = None,
    *,
    program: Path | None = None,
    folder: Path | None = None,
) -> Iterator[HiddenWindow]:
    """The app on a desktop nobody sees, on the home folder *home*, with its
    page ready to drive.

    Args:
        playwright: The one Playwright of this process.
        home: Holds the app's settings, logs and data.
        arguments: The module to run with this Python and its arguments, or
            those of *program*; the app's window when not given.
        program: A program to start instead of this Python. It must not run as
            administrator (see ``driven_app``).
        folder: The current folder to start in; the repository when not given.
    """
    port = _free_port()
    environment = {}
    if program:
        option = f"--remote-debugging-port={port}"
        environment["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = option
    else:
        arguments = ["-m", _DRIVEN_APP, str(port), *(arguments or [_APP_MODULE])]
    with hidden_program(
        home, arguments, program=program, folder=folder, environment=environment
    ) as window:
        browser = _attach(playwright, window, port, home)
        try:
            window.page = _page_of(browser)
            yield window
        finally:
            browser.close()


@contextmanager
def hidden_program(
    home: Path,
    arguments: list[str] | None = None,
    *,
    program: Path | None = None,
    folder: Path | None = None,
    environment: dict[str, str] | None = None,
) -> Iterator[HiddenWindow]:
    """Like ``hidden_window``, but only started: for a start that shows no page,
    such as one that fails.

    Args:
        environment: Variables to set besides the ones ``hidden_window`` sets.
    """
    temporary = home / "temp"
    # A home that cannot be written is a case to try, so this may fail.
    with contextlib.suppress(OSError):
        temporary.mkdir(parents=True, exist_ok=True)
    variables = {**os.environ, HOME_VARIABLE: str(home), **(environment or {})}
    if temporary.is_dir():
        variables |= {"TEMP": str(temporary), "TMP": str(temporary)}
    if program:
        command = [str(program), *(arguments or [])]
    else:
        command = [sys.executable, *(arguments or ["-m", _APP_MODULE])]
    with _desktop() as (desktop, name), _job() as job:
        process = _start(command, variables, name, job, folder or _REPOSITORY)
        try:
            yield HiddenWindow(desktop, process)
        finally:
            _kernel32.TerminateJobObject(job, 1)
            _kernel32.WaitForSingleObject(process, 10_000)
            _kernel32.CloseHandle(process)


@contextmanager
def _desktop() -> Iterator[tuple[int | None, str | None]]:
    """A new desktop that is not shown, and its name; neither when the window is
    to be shown."""
    if os.environ.get(SHOW_VARIABLE) == "1":
        yield None, None
        return
    name = f"darkroom-hidden-{uuid.uuid4().hex}"
    desktop = _checked(_user32.CreateDesktopW(name, None, None, 0, _GENERIC_ALL, None))
    try:
        yield desktop, name
    finally:
        _user32.CloseDesktop(desktop)


@contextmanager
def _job() -> Iterator[int]:
    """Holds processes together, and ends them when closed."""
    job = _checked(_kernel32.CreateJobObjectW(None, None))
    try:
        limits = _ExtendedLimits()
        limits.BasicLimitInformation.LimitFlags = _JOB_KILL_ON_CLOSE
        _checked(
            _kernel32.SetInformationJobObject(
                job,
                _JOB_EXTENDED_LIMITS,
                ctypes.byref(limits),
                ctypes.sizeof(limits),
            )
        )
        yield job
    finally:
        _kernel32.CloseHandle(job)


def _start(
    command: list[str],
    environment: dict[str, str],
    desktop: str | None,
    job: int,
    folder: Path,
) -> int:
    """Start *command* on *desktop*, or the one in use, inside *job*; returns the
    process handle."""
    startup = _StartupInfo()
    startup.cb = ctypes.sizeof(startup)
    startup.lpDesktop = desktop
    started = _ProcessInformation()
    pairs = sorted(environment.items(), key=lambda pair: pair[0].upper())
    block = ctypes.create_unicode_buffer(
        "".join(f"{key}={value}\0" for key, value in pairs) + "\0"
    )
    _checked(
        _kernel32.CreateProcessW(
            None,
            ctypes.create_unicode_buffer(subprocess.list2cmdline(command)),
            None,
            None,
            False,
            # Without a console: one would be shown on the user's desktop.
            _CREATE_SUSPENDED | _CREATE_NO_WINDOW | _CREATE_UNICODE_ENVIRONMENT,
            block,
            str(folder),
            ctypes.byref(startup),
            ctypes.byref(started),
        )
    )
    # Suspended until it is in the job, so nothing it starts escapes.
    assigned = _kernel32.AssignProcessToJobObject(job, started.hProcess)
    if assigned:
        _kernel32.ResumeThread(started.hThread)
    _kernel32.CloseHandle(started.hThread)
    _checked(assigned)
    return started.hProcess


def _free_port() -> int:
    with socket.socket() as listening:
        listening.bind(("127.0.0.1", 0))
        return listening.getsockname()[1]


def _attach(
    playwright: Playwright, window: HiddenWindow, port: int, home: Path
) -> Browser:
    """Connect to the window's browser engine once it shows the app's page."""
    # No proxy: this is a connection to this computer.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    address = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + START_WITHIN_S
    engine = "not asked yet"
    while time.monotonic() < deadline:
        if (code := window.exit_code()) is not None:
            raise RuntimeError(f"the app ended with {code}\n{_app_log(home)}")
        try:
            with opener.open(f"{address}/json/list", timeout=1) as reply:
                targets = json.load(reply)
            engine = f"it shows {[t.get('url') for t in targets]}"
        except OSError as error:
            targets = []
            engine = f"no answer: {error}"
        if any(t.get("url", "").startswith("http://127.0.0.1") for t in targets):
            return playwright.chromium.connect_over_cdp(address)
        time.sleep(0.1)
    texts = window.texts() if window.window_is_there() else "no window"
    raise RuntimeError(
        f"the window did not show the page within {START_WITHIN_S:.0f} s\n"
        f"browser engine: {engine}\nwindow: {texts}\n{_app_log(home)}"
    )


def _app_log(home: Path) -> str:
    """What the app logged: on GitHub nobody can open the file afterwards."""
    logs = sorted((home / "logs").glob("*.log"))
    text = "\n".join(log.read_text("utf-8", errors="replace") for log in logs)
    return f"app log:\n{text or 'nothing'}"


def _page_of(browser: Browser) -> Page:
    """The window's only page, once it has the app's address."""
    (page,) = [page for context in browser.contexts for page in context.pages]
    page.set_default_timeout(PAGE_WITHIN_MS)
    # Connected while the page was loading, it can still be called blank.
    page.wait_for_url("http://127.0.0.1:*/**", timeout=PAGE_WITHIN_MS)
    return page


def main() -> None:
    """Take screenshots of the window, light and dark, then close it."""
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--home", type=Path, required=True)
    parser.add_argument("--shots", type=Path, required=True)
    parser.add_argument("--width", type=int, help="as narrow as this, in pixels")
    parser.add_argument("--program", type=Path, help="an installed darkroom-gui.exe")
    args = parser.parse_args()
    args.shots.mkdir(parents=True, exist_ok=True)

    with (
        sync_playwright() as playwright,
        hidden_window(playwright, args.home, program=args.program) as app,
    ):
        if args.width:
            app.page.set_viewport_size({"width": args.width, "height": 800})
        app.page.wait_for_load_state("networkidle", timeout=PAGE_WITHIN_MS)
        for scheme in ("light", "dark"):
            app.page.emulate_media(color_scheme=scheme)
            shot = args.shots / f"window-{scheme}.png"
            app.page.screenshot(path=shot)
            print(shot)


if __name__ == "__main__":
    main()
