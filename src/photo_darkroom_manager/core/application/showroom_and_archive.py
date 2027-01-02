"""Showroom and archive: which of the darkroom's folders are also in them.

A query: whether the showroom has the album of a batch, and whether the
archive has anything of a batch or a device's folder. Where those are is the
``Showroom``'s and ``Archive``'s rule; whether a name there is the same is the
same-name rule. The two areas are asked apart, as either can be slow or not
connected. Who asks, when, and what is kept of the answers is the
``known_darkroom``'s.

Promises: nothing is changed, no run lock is taken, and the darkroom is not
read: the folders asked about are given. Only the paths expected for them are
looked at. An area that cannot be reached or read is answered as unknown with
the reason, never as "no folder". Each folder on the way is listed once,
whatever the number of folders asked about.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

from photo_darkroom_manager.core.domain.archive import Archive
from photo_darkroom_manager.core.domain.darkroom import Darkroom
from photo_darkroom_manager.core.domain.darkroom_path import DarkroomPath
from photo_darkroom_manager.core.domain.folder_view import AreaFolder
from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.domain.settings import (
    AreaUnreachable,
    require_reachable,
)
from photo_darkroom_manager.core.domain.showroom import Showroom
from photo_darkroom_manager.core.filesystem.folders import FolderFinder

__all__ = ["ShowroomAndArchive"]


class ShowroomAndArchive:
    """Finds folders of one darkroom in its showroom and archive.

    Args:
        darkroom: The darkroom: what each path is.
        showroom: Where each batch's album belongs.
        archive: Where each batch and device's folder is kept.
    """

    def __init__(
        self, darkroom: Darkroom, showroom: Showroom, archive: Archive
    ) -> None:
        self._darkroom = darkroom
        self._showroom = showroom
        self._archive = archive

    def albums(self, batches: Iterable[DarkroomPath]) -> dict[DarkroomPath, AreaFolder]:
        """Whether the showroom has the album of each of *batches*."""
        return _look(
            "showroom",
            self._showroom.root,
            batches,
            lambda path: self._showroom.path_for(self._darkroom.batch_at(path)),
        )

    def archive_folders(
        self, folders: Iterable[DarkroomPath]
    ) -> dict[DarkroomPath, AreaFolder]:
        """Whether the archive has each of *folders*, batches and device
        folders; a batch is there as soon as any of its folders is."""
        return _look("archive", self._archive.root, folders, self._kept_at)

    def _kept_at(self, path: DarkroomPath) -> Path:
        if len(path.parts) > 2:
            # A batch the archive has no place for says so for its devices too.
            self._darkroom.batch_at(DarkroomPath(path.parent))
            return self._archive.path_for(self._darkroom.part_at(path))
        return self._archive.path_for_batch(self._darkroom.batch_at(path))


def _look(
    area: str,
    root: Path,
    folders: Iterable[DarkroomPath],
    where: Callable[[DarkroomPath], Path],
) -> dict[DarkroomPath, AreaFolder]:
    """For each of *folders*, whether the area at *root* has it *where* it
    belongs; a folder whose name has no place there is unknown."""
    finder = FolderFinder(root)
    problem = None
    try:
        require_reachable(area, root)
    except AreaUnreachable as unreachable:
        problem = str(unreachable)

    def look_for(path: DarkroomPath) -> AreaFolder:
        try:
            wanted = where(path)
        except Refusal as refusal:
            return AreaFolder(None, str(refusal))
        if problem is not None:
            return AreaFolder(None, problem)
        try:
            found = finder.find(wanted)
        except OSError as error:
            return AreaFolder(None, f"the {area} cannot be read: {error}")
        return AreaFolder(found.folder is not None)

    return {path: look_for(path) for path in folders}
