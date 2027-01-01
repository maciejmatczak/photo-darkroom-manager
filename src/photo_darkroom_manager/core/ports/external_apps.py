"""External apps: starting another program, or the file manager, on a folder
or a file.

The port knows no templates: the use case renders a command line from the
user's template, and the port is handed something ready to run (7j).

Promises: ``start``, ``show_folder``, ``show_file`` and ``view_file`` return
once the program is on its way, and never wait for it to finish; a program
that cannot be started, or that exits with an error at once, is an
``AppFailed`` that says why. Nothing is read back from the program.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

__all__ = ["AppFailed", "ExternalApps"]


class AppFailed(Exception):
    """A program could not be started, or exited with an error at once.

    Not a refusal: it fails while starting the program, not before.

    Args:
        message: What went wrong, in one line.
        detail: More about it, e.g. the OS's error; ``None`` if none.
        command: The program and its arguments, once known; empty before.
        exit_code: The program's exit code when it exited at once.
    """

    def __init__(
        self,
        message: str,
        detail: str | None = None,
        *,
        command: tuple[str, ...] = (),
        exit_code: int | None = None,
    ) -> None:
        super().__init__(message if detail is None else f"{message}: {detail}")
        self.message = message
        self.detail = detail
        self.command = command
        self.exit_code = exit_code


class ExternalApps(Protocol):
    """Starts programs outside the app."""

    def start(self, command: str) -> None:
        """Start the program *command* names, with its arguments.

        Raises:
            AppFailed: The command cannot be split into a program and
                arguments, the program cannot start, or it exits with an
                error at once.
        """
        ...

    def show_folder(self, path: Path) -> None:
        """Show the folder *path* in the system's file manager.

        Raises:
            AppFailed: The file manager cannot be started.
        """
        ...

    def show_file(self, path: Path) -> None:
        """Show the folder of the file *path* in the file manager, the file
        marked where the system can; nothing is run.

        Raises:
            AppFailed: The file manager cannot be started.
        """
        ...

    def view_file(self, path: Path) -> None:
        """Open the file *path* with the program the system uses for it.

        The system runs a program or a script given this way, so the caller
        hands over only files that are safe to open.

        Raises:
            AppFailed: No program can be started for it.
        """
        ...
