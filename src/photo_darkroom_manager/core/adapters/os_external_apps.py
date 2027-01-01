"""ExternalApps through the operating system: a new process, or the file manager.

A command line is split into a program and its arguments the same way on
every system: by spaces, with double or single quotes around a part that
holds spaces, and backslashes kept as they are, so Windows paths work.
The quotes themselves are not passed on.

Promises: ``start`` returns once the program runs, after watching it for
half a second to catch an immediate exit with an error; its output is
discarded. ``show_folder`` uses the system's own file manager (Explorer,
``open`` on macOS, ``xdg-open`` elsewhere), and ``view_file`` the same way
for a file, which opens it in the system's program for it. ``show_file``
marks the file in Explorer and Finder; elsewhere it shows the folder. Every
failure is an
``AppFailed``; nothing waits for a program to finish.
"""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
from pathlib import Path

from photo_darkroom_manager.core.ports.external_apps import AppFailed

__all__ = ["OsExternalApps", "split_command"]

_EARLY_EXIT_WAIT_S = 0.5
"""How long a started program is watched for an immediate exit with an error."""


class OsExternalApps:
    """Starts programs as new processes of the operating system."""

    def start(self, command: str) -> None:
        """Start *command*; see the module's promises.

        Raises:
            AppFailed: The command cannot be split, the program cannot
                start, or it exits with an error at once.
        """
        argv = split_command(command)
        try:
            process = subprocess.Popen(
                argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
        except OSError as error:
            raise AppFailed(
                f"Could not start command: {list(argv)}", str(error), command=argv
            ) from None
        try:
            exit_code = process.wait(timeout=_EARLY_EXIT_WAIT_S)
        except subprocess.TimeoutExpired:
            return
        if exit_code != 0:
            raise AppFailed(
                f"Command exited with code {exit_code}",
                command=argv,
                exit_code=exit_code,
            )

    def show_folder(self, path: Path) -> None:
        """Show *path* in the system's file manager.

        Raises:
            AppFailed: The file manager cannot be started on *path*.
        """
        try:
            _hand_to_system(path)
        except OSError as error:
            raise AppFailed(f"Could not open folder: {path}", str(error)) from None

    def show_file(self, path: Path) -> None:
        """Show *path* in its folder in the file manager.

        Raises:
            AppFailed: The file manager cannot be started.
        """
        try:
            if sys.platform == "win32":
                # One string: Explorer reads its own quoting, and a Windows
                # file name cannot hold a quote. No shell is involved.
                subprocess.Popen(f'explorer /select,"{path}"')
            elif sys.platform == "darwin":
                subprocess.Popen(["open", "-R", str(path)])
            else:
                _hand_to_system(path.parent)
        except OSError as error:
            raise AppFailed(f"Could not show file: {path}", str(error)) from None

    def view_file(self, path: Path) -> None:
        """Open *path* with the system's program for it.

        Raises:
            AppFailed: No program can be started for it.
        """
        try:
            _hand_to_system(path)
        except OSError as error:
            raise AppFailed(f"Could not open file: {path}", str(error)) from None


def _hand_to_system(path: Path) -> None:
    """Open *path* as a double click would."""
    if sys.platform == "win32":
        os.startfile(path)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


def split_command(command: str) -> tuple[str, ...]:
    """The program and arguments of the command line *command*.

    Raises:
        AppFailed: The quotes do not match, or nothing is left to run.
    """
    try:
        parts = shlex.split(command, posix=False)
    except ValueError as error:
        raise AppFailed("Invalid command (quoting)", str(error)) from None
    if not parts:
        raise AppFailed("Command resolves to empty")
    return tuple(_strip_outer_quotes(part) for part in parts)


def _strip_outer_quotes(part: str) -> str:
    """Drop one pair of outer quotes from a part.

    ``shlex.split(..., posix=False)``, used so Windows paths keep their
    backslashes, leaves the quotes around a part inside it; a program's
    argument list must not include them.
    """
    if len(part) >= 2 and part[0] == part[-1] and part[0] in "\"'":
        return part[1:-1]
    return part
