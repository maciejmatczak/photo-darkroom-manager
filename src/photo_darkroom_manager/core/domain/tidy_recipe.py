"""The tidy recipe: what is untidy in a folder and where each file belongs.

A photo belongs in a ``PHOTOS`` folder and a video in a ``VIDEOS`` one: the
bucket of the folder it is in, or the sibling bucket when it sits in the wrong
one. Only what is in a device folder is tidied: files directly in a batch have
no device, so they are left alone with a reason (``no_device``), and a project
folder or one the darkroom does not recognise is never walked into; asked for
itself, a project folder is refused. What a photo or video
is, and which files are its own, is ``media``'s to say. It moves whole, with
its sidecars, or not at all. ``PUBLISH`` is never tidied. All three names
count in any letter case, and an existing bucket is used as it is spelled.

A photo's or video's sidecars are moved before its image or video files,
and those files wait for them. A run can stop or fail between any two
files: an image left behind is found again by the next tidy, which brings
it to its sidecars, while a sidecar left behind alone would be an other
file, and stay for ever. For the same reason what sits in the wrong bucket
moves out first: staying there, it could take a sidecar that arrives for a
photo or video of the same name.

Promises: ``plan`` never changes the disk; an unreadable folder is left
alone with a reason, and so is what would go into one, as what it holds
cannot be told; a target already taken, or wanted by two files, is a
clash of the whole photo or video, never a move; names are compared by the
same-name rule; the same folder gives the same plan.
"""

from __future__ import annotations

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
from photo_darkroom_manager.core.domain.folder_view import FolderKind
from photo_darkroom_manager.core.domain.media import (
    FolderMedia,
    MediaKind,
    Medium,
    media_in,
)
from photo_darkroom_manager.core.domain.move import Move
from photo_darkroom_manager.core.domain.no_device import without_device
from photo_darkroom_manager.core.domain.runs import LeftAlone
from photo_darkroom_manager.core.filesystem.names import name_key, same_name

__all__ = [
    "TAKEN",
    "WANTED_TWICE",
    "TakenTarget",
    "TidyClash",
    "TidyPlan",
    "TidyRecipe",
]

TAKEN = "taken"
"""A clash: another file already has the target's name."""
WANTED_TWICE = "wanted twice"
"""A clash: another file of this plan goes to the same target."""

_WHERE_WORK_IS = (FolderKind.DEVICE, FolderKind.BUCKET, FolderKind.SUBFOLDER)
"""The kinds of folder whose photos and videos are tidied."""

_BUCKET = {MediaKind.PHOTO: PHOTOS_FOLDER, MediaKind.VIDEO: VIDEOS_FOLDER}


@dataclass(frozen=True)
class TakenTarget:
    """One file of a clash whose target is not free.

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
class TidyClash:
    """A photo or video the recipe would move, but cannot: it stays whole.

    Args:
        kind: Photo or video.
        files: All its files, which all stay; sidecars first.
        taken: Those of them whose target is not free; at least one.
    """

    kind: MediaKind
    files: tuple[DarkroomPath, ...]
    taken: tuple[TakenTarget, ...]


@dataclass(frozen=True)
class TidyPlan:
    """The work of tidying a folder and everything below it.

    Args:
        path: The folder tidied.
        photos: For each photo to move, the moves of its files, each to a
            free target, in the order they are made.
        videos: The same for each video.
        clashes: Photos and videos that stay, as a target is not free.
        left_alone: What the recipe could not look into.
    """

    path: DarkroomPath
    photos: tuple[tuple[Move, ...], ...] = ()
    videos: tuple[tuple[Move, ...], ...] = ()
    clashes: tuple[TidyClash, ...] = ()
    left_alone: tuple[LeftAlone, ...] = ()

    @property
    def moves(self) -> tuple[Move, ...]:
        """Every file's move, in the order to make them: first out of the
        wrong buckets, and each photo's and video's sidecars first."""
        things = sorted(
            self.photos + self.videos, key=lambda thing: not _in_a_bucket(thing[0])
        )
        return tuple(move for thing in things for move in thing)


def _in_a_bucket(move: Move) -> bool:
    return any(same_name(move.source.parent.name, b) for b in _BUCKET.values())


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
            NotADeviceFolder: *path* is a project folder or in one.
        """
        path = self.darkroom.spelled_as_on_disk(path)
        self.darkroom.refuse_project_folder(path)
        if _in_publish(path):
            return TidyPlan(path)
        folder = self.darkroom.require_folder(path)
        planner = _Planner(self.darkroom)
        planner.walk(folder)
        return planner.plan(path)

    def untidy_media_in(
        self, path: DarkroomPath, media: FolderMedia | None = None
    ) -> int:
        """How many photos and videos directly in *path* are not where they
        belong; 0 for a folder that is not in a device folder.

        One whose target is not free counts too: it still waits. So in a
        device folder, this summed over the folder and those below it is
        what ``plan`` would move or report as clashes. ``PUBLISH``, a
        missing folder and an unreadable one give 0. *media* is what is in
        the folder, when the caller has listed it already.
        """
        if self.darkroom.kind_of(path) not in _WHERE_WORK_IS or _in_publish(path):
            return 0
        folder = self.darkroom.on_disk(path)
        if media is None:
            try:
                media = media_in(folder)
            except OSError:
                return 0
        return sum(
            len(things)
            for kind, things in (
                (MediaKind.PHOTO, media.photos),
                (MediaKind.VIDEO, media.videos),
            )
            # Asked once for the kind: finding a target lists the folder.
            if things and _target_folder(folder, kind) is not None
        )


class _Planner:
    """Collects one plan; a new one for each call of ``TidyRecipe.plan``."""

    def __init__(self, darkroom: Darkroom) -> None:
        self._darkroom = darkroom
        self._id_of = darkroom.id_finder()
        self.moves: dict[MediaKind, list[tuple[Move, ...]]] = {k: [] for k in MediaKind}
        self.clashes: list[TidyClash] = []
        self.left_alone: list[LeftAlone] = []
        self._wanted: dict[tuple[Path, str], Path] = {}
        """Each target a move of this plan goes to, and the file that moves."""
        self._listings: dict[Path, dict[str, str]] = {}

    def walk(self, folder: Path) -> None:
        path = self._id_of(folder)
        kind = self._darkroom.kind_of(path)
        if kind in (FolderKind.UNRECOGNISED, FolderKind.PROJECT):
            return
        try:
            media = media_in(folder)
            subfolders = _subfolders(folder)
            if kind is FolderKind.BATCH:
                self.left_alone += without_device(self._darkroom, path)
        except OSError as error:
            self._leave(folder, f"cannot be read: {error.strerror or error}")
            return
        for things in (media.photos, media.videos):
            if not things or kind not in _WHERE_WORK_IS:
                continue
            # Asked once for the kind: finding a target lists the folder.
            target_folder = _target_folder(folder, things[0].kind)
            if target_folder is None:
                continue
            try:
                self._listing(target_folder)
            except OSError as error:
                self._leave(target_folder, f"cannot be read: {error.strerror or error}")
                continue
            for thing in things:
                self._place(thing, target_folder)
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

    def _place(self, thing: Medium, target_folder: Path) -> None:
        """Plan moving *thing* whole into *target_folder*, or its clash."""
        wanted: dict[tuple[Path, str], Path] = {}
        taken: list[TakenTarget] = []
        for file in thing.files:
            target = target_folder / file.name
            key = (target_folder, name_key(file.name))
            first = self._wanted.get(key) or wanted.get(key)
            there = self._listing(target_folder).get(name_key(file.name))
            if first is not None:
                taken.append(self._taken(file, target, first, WANTED_TWICE))
            elif there is not None:
                taken.append(self._taken(file, target, target_folder / there, TAKEN))
            else:
                wanted[key] = file
        if taken:
            files = tuple(self._id_of(f) for f in thing.files)
            self.clashes.append(TidyClash(thing.kind, files, tuple(taken)))
            return
        self._wanted.update(wanted)
        self.moves[thing.kind].append(
            tuple(
                Move(
                    file,
                    target_folder / file.name,
                    needs=thing.sidecars if file in thing.media_files else (),
                )
                for file in thing.files
            )
        )

    def _listing(self, folder: Path) -> dict[str, str]:
        if folder not in self._listings:
            try:
                names = [p.name for p in folder.iterdir()]
            except (FileNotFoundError, NotADirectoryError):
                names = []  # it will be made, or a file is in the way
            self._listings[folder] = {name_key(n): n for n in names}
        return self._listings[folder]

    def _taken(
        self, file: Path, target: Path, taken_by: Path, reason: str
    ) -> TakenTarget:
        id_of = self._id_of
        return TakenTarget(id_of(file), id_of(target), id_of(taken_by), reason)

    def _leave(self, file: Path, reason: str) -> None:
        left = LeftAlone(self._id_of(file), reason)
        if left not in self.left_alone:
            self.left_alone.append(left)
