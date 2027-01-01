"""Whereabouts: which batches of the darkroom are also elsewhere.

A query: for each batch, whether the showroom has its album and whether the
archive has anything of it; and for each of its device folders, whether the
archive has that one. Where those are is the ``Showroom``'s and ``Archive``'s
rule; whether a name there is the same is the same-name rule.

It is a question of its own, apart from the overview: the showroom and the
archive can be slow or not connected, and the darkroom must not wait for
them.

Promises: nothing is changed, and no run lock is taken. An area that cannot
be reached or read is answered as unknown with the reason, never as "no
folder", and does not stop the other area's answers. Each folder on the way
is listed once, whatever the number of batches.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from photo_darkroom_manager.core.domain.archive import Archive
from photo_darkroom_manager.core.domain.darkroom import (
    Darkroom,
    NotABatch,
    NotADeviceFolder,
)
from photo_darkroom_manager.core.domain.darkroom_path import DARKROOM, DarkroomPath
from photo_darkroom_manager.core.domain.settings import (
    AreaUnreachable,
    require_reachable,
)
from photo_darkroom_manager.core.domain.showroom import Showroom
from photo_darkroom_manager.core.filesystem.folders import FolderFinder

__all__ = ["AreaFolder", "BatchWhereabouts", "DeviceWhereabouts", "Whereabouts"]


@dataclass(frozen=True)
class AreaFolder:
    """Whether something of the darkroom has a folder in another area.

    Args:
        there: Whether the folder is there; ``None`` when that is not known.
        problem: Why it is not known, in words for the user.
    """

    there: bool | None
    problem: str | None = None


@dataclass(frozen=True)
class DeviceWhereabouts:
    """Where one device folder of the darkroom is outside it.

    Args:
        path: The device folder, spelled as on disk.
        archive_folder: Its folder in the archive.
    """

    path: DarkroomPath
    archive_folder: AreaFolder


@dataclass(frozen=True)
class BatchWhereabouts:
    """Where one batch of the darkroom is outside it.

    Args:
        path: The batch, spelled as on disk.
        album: Its album in the showroom, which its devices share.
        archive_folder: Its folder in the archive, there as soon as any of
            its devices is, also one no longer in the darkroom.
        devices: The same for each device folder it has in the darkroom.
    """

    path: DarkroomPath
    album: AreaFolder
    archive_folder: AreaFolder
    devices: tuple[DeviceWhereabouts, ...] = ()


class Whereabouts:
    """Finds the batches of one darkroom in its showroom and archive.

    Args:
        darkroom: The darkroom: which batches there are.
        showroom: Where each batch's album belongs.
        archive: Where each device folder is kept.
    """

    def __init__(
        self, darkroom: Darkroom, showroom: Showroom, archive: Archive
    ) -> None:
        self._darkroom = darkroom
        self._showroom = showroom
        self._archive = archive

    def of_batches(self) -> tuple[BatchWhereabouts, ...]:
        """Where every folder shown as a batch is, by path.

        Raises:
            NoSuchFolder: The darkroom folder is not there.
        """
        self._darkroom.require_folder(DARKROOM)
        albums = _AreaSearch("showroom", self._showroom.root)
        kept = _AreaSearch("archive", self._archive.root)
        return tuple(
            self._of(path, albums, kept) for path in self._darkroom.batch_folders()
        )

    def _of(
        self, path: DarkroomPath, albums: _AreaSearch, kept: _AreaSearch
    ) -> BatchWhereabouts:
        device_paths = [
            DarkroomPath(path / name) for name in self._darkroom.devices_in(path)
        ]
        try:
            batch = self._darkroom.batch_at(path)
        except NotABatch as refusal:
            unknown = AreaFolder(None, str(refusal))
            return BatchWhereabouts(
                path,
                unknown,
                unknown,
                tuple(DeviceWhereabouts(p, unknown) for p in device_paths),
            )
        return BatchWhereabouts(
            path,
            albums.look_for(self._showroom.path_for(batch)),
            kept.look_for(self._archive.path_for_batch(batch)),
            tuple(DeviceWhereabouts(p, self._kept(p, kept)) for p in device_paths),
        )

    def _kept(self, path: DarkroomPath, kept: _AreaSearch) -> AreaFolder:
        try:
            folder = self._darkroom.work_folder_at(path)
        except NotADeviceFolder as refusal:
            return AreaFolder(None, str(refusal))
        return kept.look_for(self._archive.path_for(folder))


class _AreaSearch:
    """Looks for folders in one area, which may not be there at all."""

    def __init__(self, area: str, root: Path) -> None:
        self._area = area
        self._finder = FolderFinder(root)
        self._problem: str | None = None
        try:
            require_reachable(area, root)
        except AreaUnreachable as unreachable:
            self._problem = str(unreachable)

    def look_for(self, wanted: Path) -> AreaFolder:
        if self._problem is not None:
            return AreaFolder(None, self._problem)
        try:
            found = self._finder.find(wanted)
        except OSError as error:
            return AreaFolder(None, f"the {self._area} cannot be read: {error}")
        return AreaFolder(found.folder is not None)
