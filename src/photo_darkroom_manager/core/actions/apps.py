"""Direct actions: open a folder in the file manager or in an external app.

They run at once with no plan, no confirmation and no job, change no files,
and return their own result. A request that cannot be attempted raises
:class:`ActionRefusedError`; an app that cannot start is a ``failed`` result.
Starting a program and the file manager is ``adapters/os_external_apps``.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from photo_darkroom_manager.core.adapters.os_external_apps import (
    OsExternalApps,
    split_command,
)
from photo_darkroom_manager.core.domain.command_template import (
    FIRST_IMAGE,
    FOLDER,
    CommandTemplate,
    TemplateBroken,
)
from photo_darkroom_manager.core.domain.media import is_image
from photo_darkroom_manager.core.ports.external_apps import AppFailed

from ._base import ActionRefusedError, ActionResult


@dataclass(frozen=True, kw_only=True)
class OpenFolderResult(ActionResult):
    """Opening a folder in the system file manager.

    Args:
        folder: The folder opened.
    """

    folder: Path


@dataclass(frozen=True, kw_only=True)
class ExternalAppResult(ActionResult):
    """Opening a folder in an external app (cull, edit).

    Args:
        folder: The folder opened.
        command: The program and arguments started.
        exit_code: The app's exit code when it exited with an error at
            once; ``None`` when it runs, or exited cleanly at once.
    """

    folder: Path
    command: tuple[str, ...]
    exit_code: int | None = None


def _open_in_file_manager(path: Path) -> None:
    """Show *path* in the system file manager.

    Raises:
        AppFailed: The file manager cannot be started.
    """
    OsExternalApps().show_folder(path)


def open_folder(folder: Path) -> OpenFolderResult:
    """Show *folder* in the system file manager; change nothing.

    Raises:
        ActionRefusedError: *folder* does not exist.
    """
    if not folder.is_dir():
        raise ActionRefusedError(f"Folder does not exist: {folder}")
    try:
        _open_in_file_manager(folder)
    except AppFailed as error:
        return OpenFolderResult(outcome="failed", message=str(error), folder=folder)
    except OSError as error:
        return OpenFolderResult(
            outcome="failed",
            message=f"Could not open folder: {folder}: {error}",
            folder=folder,
        )
    return OpenFolderResult(outcome="ok", message=f"Opened {folder}", folder=folder)


def _first_image(folder: Path) -> Path | None:
    """The first image directly in *folder*, by name."""
    try:
        files = [f for f in folder.iterdir() if f.is_file() and is_image(f)]
    except PermissionError:
        return None
    return min(files, key=lambda p: p.name) if files else None


def _resolve_command(template: str, folder: Path) -> tuple[str, tuple[str, ...]]:
    """The command line *template* stands for on *folder*, and its parts.

    Raises:
        ActionRefusedError: The command is empty, has an unknown placeholder
            or bad quoting, or needs a first image the folder lacks.
    """
    command = CommandTemplate(template)
    try:
        tokens = command.tokens
    except TemplateBroken as error:
        raise ActionRefusedError(error.message, error.detail) from None
    values = {FOLDER: folder.resolve()}
    if FIRST_IMAGE in tokens:
        first = _first_image(values[FOLDER])
        if first is None:
            raise ActionRefusedError(
                "No image found in folder",
                "{first_image_in_folder} requires an image file as a direct "
                "child of the folder (not inside subfolders such as PHOTOS/).",
            )
        values[FIRST_IMAGE] = first.resolve()
    resolved = command.render(values)
    try:
        return resolved, split_command(resolved)
    except AppFailed as error:
        raise ActionRefusedError(error.message, error.detail) from None


def open_external_app(command: str, folder: Path) -> ExternalAppResult:
    """Start the external app *command* on *folder*; change nothing.

    In *command*, ``{folder}`` stands for the folder and
    ``{first_image_in_folder}`` for the first image directly in it, by name.

    Raises:
        ActionRefusedError: *folder* does not exist, or the command cannot
            be resolved (see :func:`_resolve_command`).
    """
    if not folder.is_dir():
        raise ActionRefusedError(f"Folder does not exist: {folder}")
    line, argv = _resolve_command(command, folder)
    try:
        OsExternalApps().start(line)
    except AppFailed as error:
        return ExternalAppResult(
            outcome="failed",
            message=str(error),
            folder=folder,
            command=argv,
            exit_code=error.exit_code,
        )
    return ExternalAppResult(
        outcome="ok",
        message="Started external application",
        folder=folder,
        command=argv,
    )
