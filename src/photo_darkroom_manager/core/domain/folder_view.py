"""The folder view: the darkroom tree as a client shows it, and its sums.

Owns what each kind of folder allows (``FolderKind.allows``), how counts of
what folders hold, the untidy and those waiting to be published too, add up
the tree, and what a view says of a folder's album and archive folder
(``AreaFolder``).

Promises: a view is immutable; its ``total`` is always its own counts plus
its children's totals, and ``untidy_total`` its own ``untidy_here`` plus
theirs, however the tree was assembled. ``to_publish`` is the files directly in
a ``PUBLISH`` folder, and for any other folder the sum of its children's.
A batch's own counts are its loose files, which have no device; they count in
its total and are never untidy. A device folder's ``PUBLISH`` holds exports of
photos already counted, so it adds nothing to the totals above it; its own view
has its counts. A project folder counts all it holds, and nothing in it is
untidy. An unrecognised folder has no counts and nothing untidy, and adds
nothing to its parent. Nothing here reads the disk.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum, StrEnum

from photo_darkroom_manager.core.domain.darkroom_path import DarkroomPath

__all__ = ["Action", "AreaFolder", "Counts", "FolderKind", "FolderView"]


class Action(StrEnum):
    """What a user can do to a folder, if its kind allows it."""

    OPEN = "open"
    NEW_BATCH = "new_batch"
    RENAME = "rename"
    ADD_DEVICE = "add_device"
    TIDY = "tidy"
    CULL = "cull"
    EDIT = "edit"
    PUBLISH = "publish"
    ARCHIVE = "archive"


class FolderKind(Enum):
    """What a folder is in the darkroom's layout; ``darkroom`` recognises it."""

    DARKROOM = "darkroom"
    YEAR = "year"
    BATCH = "batch"
    """One event, of all devices."""
    DEVICE = "device"
    """One device's part of a batch."""
    PROJECT = "project"
    """In a batch but not a device's, like a video project: shown with all it
    holds, kept and archived with the batch, never worked in."""
    PUBLISH = "publish"
    BUCKET = "bucket"
    """``PHOTOS`` or ``VIDEOS``, where tidy puts files."""
    SUBFOLDER = "subfolder"
    UNRECOGNISED = "unrecognised"
    """Outside the layout: shown by name, never walked into."""

    @property
    def actions(self) -> frozenset[Action]:
        """Everything a folder of this kind allows, whatever its state."""
        return _ALLOWS[self]

    def allows(self, action: Action) -> bool:
        return action in _ALLOWS[self]


_A = Action
_WHERE_WORK_IS = frozenset({_A.OPEN, _A.TIDY, _A.CULL, _A.EDIT, _A.ARCHIVE})
_ALLOWS: dict[FolderKind, frozenset[Action]] = {
    FolderKind.DARKROOM: frozenset({_A.OPEN, _A.NEW_BATCH}),
    FolderKind.YEAR: frozenset({_A.OPEN}),
    # Cull and edit are a device's only: a program opens one folder of photos.
    FolderKind.BATCH: frozenset(
        {_A.OPEN, _A.RENAME, _A.ADD_DEVICE, _A.TIDY, _A.ARCHIVE, _A.PUBLISH}
    ),
    FolderKind.DEVICE: _WHERE_WORK_IS | {_A.PUBLISH},
    FolderKind.PROJECT: frozenset({_A.OPEN, _A.ARCHIVE}),
    FolderKind.PUBLISH: frozenset({_A.OPEN}),
    FolderKind.BUCKET: _WHERE_WORK_IS,
    FolderKind.SUBFOLDER: _WHERE_WORK_IS,
    FolderKind.UNRECOGNISED: frozenset({_A.OPEN}),
}


@dataclass(frozen=True)
class Counts:
    """What a folder holds.

    Args:
        photos: Photos, each one or more image files.
        videos: Videos, each one or more video files.
        sidecars: Files that go with a photo or video.
        other: Files that belong to neither.
        files: Every file, whatever it is.
    """

    photos: int = 0
    videos: int = 0
    sidecars: int = 0
    other: int = 0
    files: int = 0

    def __add__(self, other: Counts) -> Counts:
        return Counts(
            self.photos + other.photos,
            self.videos + other.videos,
            self.sidecars + other.sidecars,
            self.other + other.other,
            self.files + other.files,
        )


@dataclass(frozen=True)
class AreaFolder:
    """Whether something of the darkroom has a folder in the showroom or the
    archive.

    Args:
        there: Whether the folder is there; ``None`` when that is not known.
        problem: Why it is not known, in words for the user; ``None`` when it
            was not looked at yet.
    """

    there: bool | None = None
    problem: str | None = None


@dataclass(frozen=True)
class FolderView:
    """One folder of the tree, with everything below it.

    Build one with ``of``, which works out ``total``, ``untidy_total`` and
    ``to_publish``; ``replaced`` swaps in a part read again.

    Args:
        path: The folder's id in the darkroom.
        kind: What the folder is; ``kind.allows`` says what can be done.
        here: What is directly in it, for a project folder all it holds;
            ``None`` when unrecognised.
        total: What is in it and below, ``PUBLISH`` folders below left out;
            ``None`` when unrecognised.
        untidy_here: Photos and videos directly in it that are not where
            they belong.
        untidy_total: Such photos and videos in it and below.
        to_publish: Files waiting to be published, in it and below.
        children: The folders directly in it, by name; a project folder's are
            not told apart.
        child_count: How many folders are directly in it, also when ``cut``
            left them out.
        album: Of a batch, its album in the showroom; else ``None``.
        archive_folder: Of a batch or a device's folder, its folder in the
            archive; else ``None``. Only the known darkroom tells either.
    """

    path: DarkroomPath
    kind: FolderKind
    here: Counts | None
    total: Counts | None
    untidy_here: int
    untidy_total: int
    to_publish: int
    children: tuple[FolderView, ...] = ()
    child_count: int = 0
    album: AreaFolder | None = None
    archive_folder: AreaFolder | None = None

    @classmethod
    def of(
        cls,
        path: DarkroomPath,
        kind: FolderKind,
        here: Counts | None,
        *,
        untidy_here: int = 0,
        children: tuple[FolderView, ...] = (),
    ) -> FolderView:
        """A view of *path* whose sums are worked out from *children*."""
        total = here
        if total is not None:
            for child in children:
                if child.kind is not FolderKind.PUBLISH and child.total is not None:
                    total += child.total
        untidy_total = untidy_here + sum(c.untidy_total for c in children)
        if kind is FolderKind.PUBLISH and here is not None:
            to_publish = here.files
        else:
            to_publish = sum(c.to_publish for c in children)
        return cls(
            path,
            kind,
            here,
            total,
            untidy_here,
            untidy_total,
            to_publish,
            children,
            len(children),
        )

    @property
    def name(self) -> str:
        """The folder's own name; empty for the darkroom itself."""
        return self.path.name

    def cut(self, depth: int) -> FolderView:
        """This folder with *depth* levels below it and no more; 0: the folder
        alone. Its numbers stay, also those of what is left out."""
        if depth <= 0:
            return replace(self, children=())
        return replace(self, children=tuple(c.cut(depth - 1) for c in self.children))

    def replaced(self, part: FolderView) -> FolderView:
        """This tree with *part* swapped in at its path, sums worked out again.

        A *part* whose path is not in the tree yet is added if its parent
        is, so a folder created since the tree was read can be shown.

        Raises:
            KeyError: Neither *part*'s path nor its parent is in this tree.
        """
        if part.path == self.path:
            return part
        if self.path not in part.path.parents:
            raise KeyError(part.path)
        children = list(self.children)
        for index, child in enumerate(children):
            if child.path == part.path or child.path in part.path.parents:
                children[index] = child.replaced(part)
                break
        else:
            if part.path.parent != self.path:
                raise KeyError(part.path)
            children.append(part)
            children.sort(key=lambda c: c.name)
        return FolderView.of(
            self.path,
            self.kind,
            self.here,
            untidy_here=self.untidy_here,
            children=tuple(children),
        )
