"""Changes: what can be asked for that changes the darkroom, as values.

A change says what is wanted and nothing about how; the use case that plans it
is chosen where the core is put together. Being a value, it can be planned
later than it was asked, with the settings that hold then.

Each kind says its ``kind``, the ``action`` the run lock and run logs call it,
``allows``: the answers to clashes it takes, and ``file_by_file``: whether it
moves files one by one, so that it takes a while and can be stopped between two;
the others are over in one step. Only publishing may replace a
file; tidying and archiving never do; the others have no clashes, so only
``STOP``, the answer when none was given.

Promises: ``require_allowed`` refuses any other answer (``AnswerNotAllowed``).
Nothing here reads the disk.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from photo_darkroom_manager.core.domain.batch import BatchDate, NameChange
from photo_darkroom_manager.core.domain.darkroom_path import DarkroomPath
from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.domain.runs import OnClash

__all__ = [
    "AddDevices",
    "AnswerNotAllowed",
    "Archive",
    "Change",
    "NewBatch",
    "Publish",
    "Rename",
    "Tidy",
    "require_allowed",
]

_NO_CLASHES = frozenset({OnClash.STOP})
_NEVER_REPLACING = frozenset({OnClash.STOP, OnClash.SKIP})


@dataclass(frozen=True)
class Tidy:
    """Tidy the folder at *path* and all below it."""

    kind: ClassVar[str] = "tidy"
    action: ClassVar[str] = "tidy"
    allows: ClassVar[frozenset[OnClash]] = _NEVER_REPLACING
    file_by_file: ClassVar[bool] = True

    path: DarkroomPath


@dataclass(frozen=True)
class Publish:
    """Publish the batch or the device folder at *path*."""

    kind: ClassVar[str] = "publish"
    action: ClassVar[str] = "publish"
    allows: ClassVar[frozenset[OnClash]] = frozenset(OnClash)
    file_by_file: ClassVar[bool] = True

    path: DarkroomPath


@dataclass(frozen=True)
class Archive:
    """Archive the batch at *path*, or a folder in it."""

    kind: ClassVar[str] = "archive"
    action: ClassVar[str] = "archive"
    allows: ClassVar[frozenset[OnClash]] = _NEVER_REPLACING
    file_by_file: ClassVar[bool] = True

    path: DarkroomPath


@dataclass(frozen=True)
class Rename:
    """Give the batch at *path* the date or title in *change*."""

    kind: ClassVar[str] = "rename"
    action: ClassVar[str] = "rename"
    allows: ClassVar[frozenset[OnClash]] = _NO_CLASHES
    file_by_file: ClassVar[bool] = False

    path: DarkroomPath
    change: NameChange


@dataclass(frozen=True)
class NewBatch:
    """Start a batch on *date* for *devices*; ``None`` means the main one."""

    kind: ClassVar[str] = "new_batch"
    action: ClassVar[str] = "new_batch"
    allows: ClassVar[frozenset[OnClash]] = _NO_CLASHES
    file_by_file: ClassVar[bool] = False

    devices: tuple[str, ...] | None
    date: BatchDate
    title: str | None = None


@dataclass(frozen=True)
class AddDevices:
    """Give the batch at *path* the *devices* it lacks."""

    kind: ClassVar[str] = "add_devices"
    action: ClassVar[str] = "new_batch"
    allows: ClassVar[frozenset[OnClash]] = _NO_CLASHES
    file_by_file: ClassVar[bool] = False

    path: DarkroomPath
    devices: tuple[str, ...]


Change = Tidy | Publish | Archive | Rename | NewBatch | AddDevices


class AnswerNotAllowed(Refusal):
    """A change was given an answer to clashes that it does not take."""

    def __init__(self, change: Change, on_clash: OnClash) -> None:
        super().__init__(
            f"{change.kind} does not take {on_clash.value!r} as the answer to clashes"
        )


def require_allowed(change: Change, on_clash: OnClash) -> None:
    """Refuse an answer to clashes that *change* does not take.

    Raises:
        AnswerNotAllowed: It does not.
    """
    if on_clash not in change.allows:
        raise AnswerNotAllowed(change, on_clash)
