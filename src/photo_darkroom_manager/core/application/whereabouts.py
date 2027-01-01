"""Whereabouts: which batches of the darkroom are also elsewhere.

A query: for each batch, whether the showroom has its album, whether the
archive has its folder, and which other devices' batches share its album.
Where those are is the ``Showroom``'s and ``Archive``'s rule; whether a name
there is the same is the same-name rule.

It is a question of its own, apart from the overview: the showroom and the
archive can be slow or not connected, and the darkroom must not wait for
them.

Promises: nothing is changed, and no run lock is taken. An area that cannot
be reached or read is answered as unknown with the reason, never as "no
folder", and does not stop the other area's answers. Each folder on the way
is listed once, whatever the number of batches. Sharing an album is read
from the names in the darkroom alone, so it is answered with the showroom
away too; batches no longer in the darkroom are not counted.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from photo_darkroom_manager.core.domain.archive import Archive
from photo_darkroom_manager.core.domain.batch import Batch, InvalidName
from photo_darkroom_manager.core.domain.darkroom import (
    BatchFolder,
    Darkroom,
    NotABatch,
)
from photo_darkroom_manager.core.domain.darkroom_path import DARKROOM, DarkroomPath
from photo_darkroom_manager.core.domain.settings import (
    AreaUnreachable,
    require_reachable,
)
from photo_darkroom_manager.core.domain.showroom import Showroom
from photo_darkroom_manager.core.filesystem.folders import FolderFinder
from photo_darkroom_manager.core.filesystem.names import name_key

__all__ = ["AreaFolder", "BatchWhereabouts", "Whereabouts"]


@dataclass(frozen=True)
class AreaFolder:
    """Whether a batch has a folder in the showroom or the archive.

    Args:
        there: Whether the folder is there; ``None`` when that is not known.
        problem: Why it is not known, in words for the user.
    """

    there: bool | None
    problem: str | None = None


@dataclass(frozen=True)
class BatchWhereabouts:
    """Where one batch of the darkroom is outside it.

    Args:
        path: The batch, spelled as on disk.
        album: Its album in the showroom.
        archive_folder: Its folder in the archive.
        album_shared_with: The other devices whose batch in the darkroom goes
            to the same album, by name.
    """

    path: DarkroomPath
    album: AreaFolder
    archive_folder: AreaFolder
    album_shared_with: tuple[str, ...] = ()


class Whereabouts:
    """Finds the batches of one darkroom in its showroom and archive.

    Args:
        darkroom: The darkroom: which batches there are.
        showroom: Where each batch's album belongs.
        archive: Where each batch is kept.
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
        batches: list[tuple[DarkroomPath, Batch | str]] = []
        devices_of_album: defaultdict[tuple[str, ...], set[str]] = defaultdict(set)
        for path in self._darkroom.batch_folders():
            try:
                batch = self._darkroom.batch_at(path)
            except (NotABatch, InvalidName) as refusal:
                batches.append((path, str(refusal)))
                continue
            batches.append((path, batch))
            devices_of_album[self._album_key(batch)].add(batch.device)

        albums = _AreaSearch("showroom", self._showroom.root)
        kept = _AreaSearch("archive", self._archive.root)
        found: list[BatchWhereabouts] = []
        for path, batch in batches:
            if isinstance(batch, str):
                unknown = AreaFolder(None, batch)
                found.append(BatchWhereabouts(path, unknown, unknown))
                continue
            others = devices_of_album[self._album_key(batch)] - {batch.device}
            found.append(
                BatchWhereabouts(
                    path,
                    albums.look_for(self._showroom.path_for(batch)),
                    kept.look_for(self._archive.path_for(BatchFolder(batch))),
                    tuple(sorted(others)),
                )
            )
        return tuple(found)

    def _album_key(self, batch: Batch) -> tuple[str, ...]:
        """Equal for the batches whose files go to one album."""
        below = self._showroom.path_for(batch).relative_to(self._showroom.root)
        return tuple(name_key(part) for part in below.parts)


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
