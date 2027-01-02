"""Opening: handing a folder to the file manager, a cull app or an edit app,
and a file of a publish clash to the system's viewer. ``Opening.open`` is the
one way in, told what for (``OpenWhat``).

The file manager also shows a batch's album in the showroom and its folder
in the archive; and one file of ``PUBLISH`` or of the album is opened, so
that the two sides of a publish clash can be compared. All of these hand a
folder or a file to another program and read nothing back: no preview, no
plan, no report, nothing changes on disk. Each call gives back the asked
folder's (for a file, its device folder's) path in the darkroom, spelled as
on disk, for the client to show. The use case renders the user's command template for
the folder; the port is given a command ready to run.

Promises: a folder is only handed over by its path in the darkroom, never a
full path. A file is asked for by its device folder and its name, and found
among the names the folder lists, so a name can reach nothing outside ``PUBLISH``
or the album; one that is not there is ``NoSuchFile``. The system runs the
programs and scripts it is asked to open, so only an image or video file is
opened; any other is only shown in its folder. Culling and editing are known
to be on or off before asking (``culling_enabled``, ``editing_enabled``);
asking while off is a ``NotConfigured``. A template that cannot be rendered
is refused with ``TemplateBroken``, and one that needs an image the folder
does not hold with ``NoImageFound``, both before any program starts. A
program that fails to start is the port's ``AppFailed``, not a refusal. The
first image is looked up only when the template uses it: the first by name
directly in the folder, else the first by name in its ``PHOTOS``.

An album or archive folder is asked for by the darkroom path of the batch or
of any folder in it; the folder is found by the same-name
rule. An area that cannot be reached is an ``AreaUnreachable``, a folder that
is not there a ``NoAreaFolder``; no folder is ever made in order to show it.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

import structlog

from photo_darkroom_manager.core.domain.archive import Archive
from photo_darkroom_manager.core.domain.command_template import (
    FIRST_IMAGE,
    FOLDER,
    CommandTemplate,
)
from photo_darkroom_manager.core.domain.darkroom import (
    PHOTOS_FOLDER,
    PUBLISH_FOLDER,
    Darkroom,
    own_folder_in,
)
from photo_darkroom_manager.core.domain.darkroom_path import DarkroomPath
from photo_darkroom_manager.core.domain.media import is_image, is_media
from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.domain.settings import (
    AreaUnreachable,
    require_reachable,
)
from photo_darkroom_manager.core.domain.showroom import Showroom
from photo_darkroom_manager.core.filesystem.folders import FolderFinder
from photo_darkroom_manager.core.filesystem.names import find_same_name
from photo_darkroom_manager.core.ports.external_apps import ExternalApps

__all__ = [
    "NoAreaFolder",
    "NoImageFound",
    "NoSuchFile",
    "NotConfigured",
    "OpenWhat",
    "Opening",
]

log = structlog.get_logger(__name__)


class OpenWhat(StrEnum):
    """What to open of a folder of the darkroom."""

    FOLDER = "folder"
    """The folder itself, in the file manager."""
    CULL = "cull"
    EDIT = "edit"
    ALBUM = "album"
    ARCHIVE_FOLDER = "archive_folder"
    FILE_TO_PUBLISH = "file_to_publish"
    """Our side of a publish clash; it needs the file's name."""
    FILE_IN_ALBUM = "file_in_album"
    """The showroom's side of it; it needs the file's name."""


class NotConfigured(Refusal):
    """The command for culling or editing is not set; nothing was started."""

    def __init__(self, what: str) -> None:
        super().__init__(f"no command is set for {what}")
        self.what = what


class NoImageFound(Refusal):
    """The template needs an image in the folder or its PHOTOS, and has none."""

    def __init__(self, path: DarkroomPath) -> None:
        super().__init__(
            f"no image in {path.as_posix() or 'the darkroom'} or in its PHOTOS folder"
        )
        self.path = path


class NoAreaFolder(Refusal):
    """The batch has no folder in the showroom or archive to show."""

    def __init__(self, area: str, path: DarkroomPath, message: str) -> None:
        super().__init__(message)
        self.area = area
        self.path = path


class NoSuchFile(Refusal):
    """There is no file of that name to open; nothing was started."""

    def __init__(self, name: str, where: str) -> None:
        super().__init__(f"{name} is not in {where} any more")
        self.name = name


class Opening:
    """Opens folders of one darkroom in other programs.

    Args:
        darkroom: The darkroom: where each path is on disk.
        apps: Starts programs and shows folders.
        cull_command: How to open a folder for culling; ``None``: off.
        edit_command: How to open a folder for editing; ``None``: off.
        showroom: Where each batch's album belongs.
        archive: Where each batch is kept.
    """

    def __init__(
        self,
        darkroom: Darkroom,
        apps: ExternalApps,
        cull_command: CommandTemplate | None,
        edit_command: CommandTemplate | None,
        showroom: Showroom,
        archive: Archive,
    ) -> None:
        self.darkroom = darkroom
        self.showroom = showroom
        self.archive = archive
        self.apps = apps
        self.cull_command = cull_command
        self.edit_command = edit_command

    @property
    def culling_enabled(self) -> bool:
        """True when a command for culling is set."""
        return self.cull_command is not None

    @property
    def editing_enabled(self) -> bool:
        """True when a command for editing is set."""
        return self.edit_command is not None

    def open(
        self, path: DarkroomPath, what: OpenWhat, name: str | None = None
    ) -> DarkroomPath:
        """Open *what* of the folder at *path*, and return its path as on disk.

        Args:
            path: The folder; for a file of a clash, its device folder or batch.
            what: Which program, and which of the folder's places.
            name: The file, for a side of a publish clash.

        Raises:
            ValueError: A side of a clash was asked for without a *name*.
            Refusal, AppFailed: As the method for *what*.
        """
        match what:
            case OpenWhat.FOLDER:
                return self.in_file_manager(path)
            case OpenWhat.CULL:
                return self.for_culling(path)
            case OpenWhat.EDIT:
                return self.for_editing(path)
            case OpenWhat.ALBUM:
                return self.album_in_file_manager(path)
            case OpenWhat.ARCHIVE_FOLDER:
                return self.archive_folder_in_file_manager(path)
            case OpenWhat.FILE_TO_PUBLISH | OpenWhat.FILE_IN_ALBUM:
                if name is None:
                    raise ValueError(f"no file name was given for {what}")
                if what is OpenWhat.FILE_TO_PUBLISH:
                    return self.file_to_publish(path, name)
                return self.file_in_album(path, name)

    def in_file_manager(self, path: DarkroomPath) -> DarkroomPath:
        """Show the folder at *path* in the system's file manager.

        Raises:
            NoSuchFolder: There is no folder at *path*.
            AppFailed: The file manager cannot be started.
        """
        path = self.darkroom.spelled_as_on_disk(path)
        self.apps.show_folder(self.darkroom.require_folder(path))
        log.info("open", path=path.as_posix())
        return path

    def album_in_file_manager(self, path: DarkroomPath) -> DarkroomPath:
        """Show the album of the batch that *path* is, or is in, in the file
        manager.

        Raises:
            NotABatch: *path* is not in a batch.
            AreaUnreachable: The showroom is not there.
            NoAreaFolder: The showroom has no such album.
            AppFailed: The file manager cannot be started.
        """
        path = self.darkroom.spelled_as_on_disk(path)
        batch = self.darkroom.batch_of(path)
        missing = f"there is no album for {batch.name} in the showroom yet"
        self._show_in_area(
            "showroom",
            self.showroom.root,
            self.showroom.path_for(batch),
            path,
            missing,
        )
        return path

    def archive_folder_in_file_manager(self, path: DarkroomPath) -> DarkroomPath:
        """Show the archive folder of *path* in the file manager.

        *path* is a batch, a folder in it or one further down, which need not
        be in the darkroom any more.

        Raises:
            NotABatch, NotADeviceFolder: *path* is none of these.
            AreaUnreachable: The archive is not there.
            NoAreaFolder: The archive holds nothing of it.
            AppFailed: The file manager cannot be started.
        """
        path = self.darkroom.spelled_as_on_disk(path)
        if len(path.parts) <= 2:
            wanted = self.archive.path_for_batch(self.darkroom.batch_at(path))
        else:
            wanted = self.archive.path_for(self.darkroom.part_at(path))
        what = "/".join(path.parts[1:])
        missing = f"nothing of {what} is in the archive yet"
        self._show_in_area("archive", self.archive.root, wanted, path, missing)
        return path

    def file_to_publish(self, path: DarkroomPath, name: str) -> DarkroomPath:
        """Open the file *name* of the ``PUBLISH`` of the device folder at *path*.

        Raises:
            NotADeviceFolder, NotABatch: *path* is not a device folder.
            NoSuchFolder: There is no folder at *path*.
            NoSuchFile: ``PUBLISH`` holds no file of that name.
            AppFailed: No program can be started for it.
        """
        path = self.darkroom.spelled_as_on_disk(path)
        folder = self.darkroom.device_folder_at(path)
        self.darkroom.require_folder(path)
        self._open_file(self.darkroom.publish_folder(folder), name, PUBLISH_FOLDER)
        return path

    def file_in_album(self, path: DarkroomPath, name: str) -> DarkroomPath:
        """Open the file *name* of the album of the batch that *path* is, or is in.

        Raises:
            NotABatch: *path* is not in a batch.
            AreaUnreachable: The showroom is not there.
            NoSuchFile: The album holds no file of that name.
            AppFailed: No program can be started for it.
        """
        path = self.darkroom.spelled_as_on_disk(path)
        batch = self.darkroom.batch_of(path)
        require_reachable("showroom", self.showroom.root)
        self._open_file(self.showroom.path_for(batch), name, "the album")
        return path

    def _open_file(self, folder: Path, name: str, where: str) -> None:
        """Open the entry of *folder* that has the name *name*.

        Only a name the folder lists is used, so *name* cannot lead elsewhere.
        """
        try:
            names = [entry.name for entry in folder.iterdir()]
        except FileNotFoundError:
            names = []
        found = find_same_name(names, name)
        if found is None:
            raise NoSuchFile(name, where)
        file = folder / found
        if file.is_dir():
            self.apps.show_folder(file)
        elif is_media(file):
            self.apps.view_file(file)
        else:
            self.apps.show_file(file)
        log.info("open_file", file=str(file))

    def _show_in_area(
        self,
        area: str,
        root: Path,
        wanted: Path,
        path: DarkroomPath,
        missing: str,
    ) -> None:
        require_reachable(area, root)
        try:
            found = FolderFinder(root).find(wanted)
        except OSError:
            raise AreaUnreachable(area, root) from None
        if found.file_in_the_way is not None:
            raise NoAreaFolder(
                area,
                path,
                f"a file is where a folder should be: {found.file_in_the_way}",
            )
        if found.folder is None:
            raise NoAreaFolder(area, path, f"{missing}: {wanted}")
        self.apps.show_folder(found.folder)
        log.info("open", area=area, path=path.as_posix())

    def for_culling(self, path: DarkroomPath) -> DarkroomPath:
        """Open the folder at *path* in the culling app.

        Raises:
            NotConfigured: No culling command is set.
            NoSuchFolder: There is no folder at *path*.
            NotADeviceFolder: *path* is a project folder or in one.
            TemplateBroken: The command cannot be rendered.
            NoImageFound: The command needs an image the folder lacks.
            AppFailed: The program cannot be started, or exits at once.
        """
        return self._start("cull", self.cull_command, path)

    def for_editing(self, path: DarkroomPath) -> DarkroomPath:
        """Open the folder at *path* in the editing app.

        Raises:
            NotConfigured, NoSuchFolder, NotADeviceFolder, TemplateBroken,
                NoImageFound, AppFailed: As ``for_culling``, for the editing
                command.
        """
        return self._start("edit", self.edit_command, path)

    def _start(
        self, what: str, template: CommandTemplate | None, path: DarkroomPath
    ) -> DarkroomPath:
        if template is None:
            raise NotConfigured(what)
        path = self.darkroom.spelled_as_on_disk(path)
        folder = self.darkroom.require_folder(path)
        self.darkroom.refuse_project_folder(path)
        values = {FOLDER: folder}
        if FIRST_IMAGE in template.tokens:
            values[FIRST_IMAGE] = self._first_image(path, folder)
        self.apps.start(template.render(values))
        log.info(what, path=path.as_posix())
        return path

    def _first_image(self, path: DarkroomPath, folder: Path) -> Path:
        for where in (folder, own_folder_in(folder, PHOTOS_FOLDER)):
            images = _images_in(where)
            if images:
                return min(images, key=lambda f: f.name)
        raise NoImageFound(path)


def _images_in(folder: Path) -> list[Path]:
    try:
        return [f for f in folder.iterdir() if f.is_file() and is_image(f)]
    except OSError:
        return []
