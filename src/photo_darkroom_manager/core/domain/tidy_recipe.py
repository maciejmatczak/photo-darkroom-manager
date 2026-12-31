"""The tidy recipe: what is untidy in a folder and where each file belongs.

A photo belongs in a ``PHOTOS`` folder and a video in a ``VIDEOS`` one:
the bucket of the folder it is in, or the sibling bucket when it sits in
the wrong one. Files sharing a name before the first dot (a photo and its
``.xmp``) form a group and go together, to the group's bucket. ``PUBLISH``
is never tidied. All three names count in any letter case, and an existing
bucket is used as it is spelled.

Promises: ``plan`` never changes the disk; a file it cannot place (a
photo and a video sharing a name, an unreadable folder) is left alone with
a reason, never guessed; a target already taken, or wanted by two files,
is a clash, never a move; names are compared by the same-name rule; the
same folder gives the same plan.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from photo_darkroom_manager.core.domain.darkroom import (
    PHOTOS_FOLDER,
    VIDEOS_FOLDER,
    Darkroom,
    is_publish_name,
    own_folder_in,
)
from photo_darkroom_manager.core.domain.darkroom_path import DarkroomPath
from photo_darkroom_manager.core.domain.media import MediaKind, is_photo, is_video
from photo_darkroom_manager.core.domain.move import Move
from photo_darkroom_manager.core.domain.runs import LeftAlone
from photo_darkroom_manager.core.filesystem.names import name_key, same_name

__all__ = ["TAKEN", "WANTED_TWICE", "TidyClash", "TidyPlan", "TidyRecipe"]

TAKEN = "taken"
"""A clash: another file already has the target's name."""
WANTED_TWICE = "wanted twice"
"""A clash: another file of this plan goes to the same target."""

_BUCKET = {MediaKind.PHOTO: PHOTOS_FOLDER, MediaKind.VIDEO: VIDEOS_FOLDER}


@dataclass(frozen=True)
class TidyClash:
    """A file the recipe would move, but its target is not free.

    Args:
        file: The file, in the darkroom.
        target: Where the recipe sends it.
        taken_by: The file already there, or the other file of this plan
            that goes there first.
        reason: ``TAKEN`` or ``WANTED_TWICE``.
    """

    file: DarkroomPath
    target: DarkroomPath
    taken_by: DarkroomPath
    reason: str


@dataclass(frozen=True)
class TidyPlan:
    """The work of tidying a folder and everything below it, file by file.

    Args:
        path: The folder tidied.
        photos: Photos and their group, each to a free target.
        videos: Videos and their group, each to a free target.
        clashes: Files that stay, because their target is not free.
        left_alone: Files the recipe does not know where to put.
    """

    path: DarkroomPath
    photos: tuple[Move, ...] = ()
    videos: tuple[Move, ...] = ()
    clashes: tuple[TidyClash, ...] = ()
    left_alone: tuple[LeftAlone, ...] = ()


@dataclass(frozen=True)
class _Group:
    """Files of one folder sharing a name before the first dot."""

    files: tuple[Path, ...]
    kind: MediaKind | None
    """``None`` for a group that is a photo and a video at once."""


def _groups(folder: Path) -> Iterator[_Group]:
    """The groups of photos or videos in *folder* that hold a media file.

    Raises:
        OSError: *folder* cannot be listed.
    """
    by_stem: dict[str, list[Path]] = {}
    for item in sorted(folder.iterdir()):
        if item.is_file():
            by_stem.setdefault(name_key(item.name.split(".")[0]), []).append(item)
    for files in by_stem.values():
        extensions = [f.name.split(".", 1)[-1] for f in files]
        photo, video = is_photo(extensions), is_video(extensions)
        if photo and video:
            yield _Group(tuple(files), None)
        elif photo or video:
            yield _Group(tuple(files), MediaKind.PHOTO if photo else MediaKind.VIDEO)


def _target_folder(folder: Path, kind: MediaKind) -> Path | None:
    """Where a group of *kind* in *folder* belongs; ``None``: it is there."""
    bucket = _BUCKET[kind]
    if same_name(folder.name, bucket):
        return None
    if any(same_name(folder.name, other) for other in _BUCKET.values()):
        return own_folder_in(folder.parent, bucket)
    return own_folder_in(folder, bucket)


def _in_publish(path: DarkroomPath) -> bool:
    return any(is_publish_name(name) for name in path.parts)


def _subfolders(folder: Path) -> list[Path]:
    return sorted(p for p in folder.iterdir() if p.is_dir())


class TidyRecipe:
    """Plans tidying folders of *darkroom*."""

    def __init__(self, darkroom: Darkroom) -> None:
        self.darkroom = darkroom

    def plan(self, path: DarkroomPath) -> TidyPlan:
        """The plan for tidying *path* and every folder below it; the plan's
        ``path`` is spelled as on disk.

        Raises:
            NoSuchFolder: There is no folder at *path*.
        """
        path = self.darkroom.spelled_as_on_disk(path)
        if _in_publish(path):
            return TidyPlan(path)
        folder = self.darkroom.require_folder(path)
        planner = _Planner(self.darkroom)
        planner.walk(folder)
        return planner.plan(path)

    def untidy_files_in(self, path: DarkroomPath) -> int:
        """How many files directly in *path* are not where they belong.

        Every file of a group counts, sidecars too, and so does a file whose
        target is not free: it still waits. Files left alone do not count:
        tidying could not change them. ``PUBLISH``, a missing folder and an
        unreadable one give 0.
        """
        if _in_publish(path):
            return 0
        folder = self.darkroom.on_disk(path)
        try:
            return sum(
                len(g.files)
                for g in _groups(folder)
                if g.kind is not None and _target_folder(folder, g.kind) is not None
            )
        except OSError:
            return 0


class _Planner:
    """Collects one plan; a new one for each call of ``TidyRecipe.plan``."""

    def __init__(self, darkroom: Darkroom) -> None:
        self.darkroom = darkroom
        self.moves: dict[MediaKind, list[Move]] = {k: [] for k in MediaKind}
        self.clashes: list[TidyClash] = []
        self.left_alone: list[LeftAlone] = []
        self._wanted: dict[tuple[Path, str], Path] = {}
        self._listings: dict[Path, dict[str, str]] = {}

    def walk(self, folder: Path) -> None:
        try:
            groups = list(_groups(folder))
            subfolders = _subfolders(folder)
        except OSError as error:
            self._leave(folder, f"cannot be read: {error.strerror or error}")
            return
        target_folders = {
            kind: _target_folder(folder, kind)
            for kind in {group.kind for group in groups}
            if kind is not None
        }
        for group in groups:
            if group.kind is None:
                for file in group.files:
                    self._leave(file, "a photo and a video share its name")
                continue
            target_folder = target_folders[group.kind]
            if target_folder is not None:
                for file in group.files:
                    self._place(file, target_folder / file.name, group.kind)
        for subfolder in subfolders:
            if not is_publish_name(subfolder.name):
                self.walk(subfolder)

    def plan(self, path: DarkroomPath) -> TidyPlan:
        photos = self.moves[MediaKind.PHOTO]
        videos = self.moves[MediaKind.VIDEO]
        return TidyPlan(
            path,
            tuple(photos),
            tuple(videos),
            tuple(self.clashes),
            tuple(self.left_alone),
        )

    def _place(self, file: Path, target: Path, kind: MediaKind) -> None:
        key = (target.parent, name_key(target.name))
        first = self._wanted.get(key)
        if first is not None:
            self._clash(file, target, first, WANTED_TWICE)
            return
        self._wanted[key] = file
        there = self._listing(target.parent).get(name_key(target.name))
        if there is not None:
            self._clash(file, target, target.parent / there, TAKEN)
            return
        self.moves[kind].append(Move(file, target))

    def _listing(self, folder: Path) -> dict[str, str]:
        if folder not in self._listings:
            try:
                names = [p.name for p in folder.iterdir()]
            except OSError:
                names = []
            self._listings[folder] = {name_key(n): n for n in names}
        return self._listings[folder]

    def _clash(self, file: Path, target: Path, taken_by: Path, reason: str) -> None:
        id_of = self.darkroom.id_of
        clash = TidyClash(id_of(file), id_of(target), id_of(taken_by), reason)
        self.clashes.append(clash)

    def _leave(self, file: Path, reason: str) -> None:
        self.left_alone.append(LeftAlone(self.darkroom.id_of(file), reason))
