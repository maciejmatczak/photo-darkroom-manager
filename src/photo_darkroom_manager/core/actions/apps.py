"""Direct actions: open a folder in the file manager or in an external app.

They run at once with no plan, no confirmation and no job, change no files,
and return their own result. A request that cannot be attempted raises
:class:`ActionRefusedError`; an app that cannot start is a ``failed`` result.
The work is ``application/opening``'s, through the ``ExternalApps`` port; this
module keeps the engine's results and refusals for the CLI until it moves to
the core's front door (migration step M5).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from photo_darkroom_manager.core.adapters.os_external_apps import (
    OsExternalApps,
    split_command,
)
from photo_darkroom_manager.core.application.opening import NoImageFound, Opening
from photo_darkroom_manager.core.domain.command_template import (
    CommandTemplate,
    TemplateBroken,
)
from photo_darkroom_manager.core.domain.darkroom import Darkroom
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


class _Apps:
    """The OS's external apps, remembering the command line last started."""

    def __init__(self) -> None:
        self.line: str | None = None

    def start(self, command: str) -> None:
        self.line = command
        OsExternalApps().start(command)

    def show_folder(self, path: Path) -> None:
        _open_in_file_manager(path)


def open_folder(folder: Path, darkroom: Darkroom) -> OpenFolderResult:
    """Show *folder*, a folder of *darkroom*, in the system file manager.

    Raises:
        ActionRefusedError: *folder* does not exist.
    """
    if not folder.is_dir():
        raise ActionRefusedError(f"Folder does not exist: {folder}")
    opening = Opening(darkroom, _Apps(), None, None)
    try:
        opening.in_file_manager(darkroom.id_of(folder))
    except AppFailed as error:
        return OpenFolderResult(outcome="failed", message=str(error), folder=folder)
    except OSError as error:
        return OpenFolderResult(
            outcome="failed",
            message=f"Could not open folder: {folder}: {error}",
            folder=folder,
        )
    return OpenFolderResult(outcome="ok", message=f"Opened {folder}", folder=folder)


def open_external_app(
    command: str, folder: Path, darkroom: Darkroom, *, editing: bool = False
) -> ExternalAppResult:
    """Start the external app *command* on *folder*, a folder of *darkroom*,
    for editing or, by default, for culling.

    In *command*, ``{folder}`` stands for the folder and
    ``{first_image_in_folder}`` for the first image directly in it, by name.

    Raises:
        ActionRefusedError: *folder* does not exist, or the command cannot
            be resolved: it is empty, has an unknown placeholder or bad
            quoting, or needs a first image the folder lacks.
    """
    if not folder.is_dir():
        raise ActionRefusedError(f"Folder does not exist: {folder}")
    apps = _Apps()
    template = CommandTemplate(command)
    opening = Opening(darkroom, apps, template, template)
    open_for = opening.for_editing if editing else opening.for_culling
    try:
        open_for(darkroom.id_of(folder))
    except TemplateBroken as broken:
        raise ActionRefusedError(broken.message, broken.detail) from None
    except NoImageFound:
        raise ActionRefusedError(
            "No image found in folder",
            "{first_image_in_folder} requires an image file as a direct "
            "child of the folder (not inside subfolders such as PHOTOS/).",
        ) from None
    except AppFailed as error:
        if not error.command:  # refused before a program was started
            raise ActionRefusedError(error.message, error.detail) from None
        return ExternalAppResult(
            outcome="failed",
            message=str(error),
            folder=folder,
            command=error.command,
            exit_code=error.exit_code,
        )
    assert apps.line is not None
    return ExternalAppResult(
        outcome="ok",
        message="Started external application",
        folder=folder,
        command=split_command(apps.line),
    )
