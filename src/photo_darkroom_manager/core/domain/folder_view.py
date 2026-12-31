"""The folder view: the darkroom tree as a client shows it, and its sums.

Owns what each kind of folder allows (``FolderKind.allows``), and how
counts of files, untidy ones too, add up the tree.

Promises: a view is immutable; its ``total`` is always its own counts plus
its children's totals, and ``untidy_total`` its own ``untidy_here`` plus
theirs, however the tree was assembled. An unrecognised folder has no
counts and no untidy files, and adds nothing to its parent. Nothing here
reads the disk.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, StrEnum

from photo_darkroom_manager.core.domain.darkroom_path import DarkroomPath

__all__ = ["Action", "Counts", "FolderKind", "FolderView"]


class Action(StrEnum):
    """What a user can do to a folder, if its kind allows it."""

    OPEN = "open"
    NEW_BATCH = "new_batch"
    RENAME = "rename"
    TIDY = "tidy"
    CULL = "cull"
    EDIT = "edit"
    PUBLISH = "publish"
    ARCHIVE = "archive"


class FolderKind(Enum):
    """What a folder is in the darkroom's layout; ``darkroom`` recognises it."""

    DARKROOM = "darkroom"
    DEVICE = "device"
    YEAR = "year"
    BATCH = "batch"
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
_IN_A_BATCH = frozenset({_A.OPEN, _A.TIDY, _A.CULL, _A.EDIT, _A.ARCHIVE})
_ALLOWS: dict[FolderKind, frozenset[Action]] = {
    FolderKind.DARKROOM: frozenset({_A.OPEN}),
    FolderKind.DEVICE: frozenset({_A.OPEN, _A.NEW_BATCH}),
    FolderKind.YEAR: frozenset({_A.OPEN}),
    FolderKind.BATCH: _IN_A_BATCH | {_A.RENAME, _A.PUBLISH},
    FolderKind.PUBLISH: frozenset({_A.OPEN}),
    FolderKind.BUCKET: _IN_A_BATCH,
    FolderKind.SUBFOLDER: _IN_A_BATCH,
    FolderKind.UNRECOGNISED: frozenset({_A.OPEN}),
}


@dataclass(frozen=True)
class Counts:
    """How many photos, videos and other files a folder holds."""

    photos: int = 0
    videos: int = 0
    other: int = 0

    def __add__(self, other: Counts) -> Counts:
        return Counts(
            self.photos + other.photos,
            self.videos + other.videos,
            self.other + other.other,
        )


@dataclass(frozen=True)
class FolderView:
    """One folder of the tree, with everything below it.

    Build one with ``of``, which works out ``total`` and
    ``untidy_total``; ``replaced`` swaps in a part read again.

    Args:
        path: The folder's id in the darkroom.
        kind: What the folder is; ``kind.allows`` says what can be done.
        here: Files directly in it; ``None`` when unrecognised.
        total: Files in it and below; ``None`` when unrecognised.
        untidy_here: Files directly in it that are not where they belong.
        untidy_total: Such files in it and below.
        children: The folders directly in it, by name.
    """

    path: DarkroomPath
    kind: FolderKind
    here: Counts | None
    total: Counts | None
    untidy_here: int
    untidy_total: int
    children: tuple[FolderView, ...] = ()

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
                if child.total is not None:
                    total += child.total
        untidy_total = untidy_here + sum(c.untidy_total for c in children)
        return cls(path, kind, here, total, untidy_here, untidy_total, children)

    @property
    def name(self) -> str:
        """The folder's own name; empty for the darkroom itself."""
        return self.path.name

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
