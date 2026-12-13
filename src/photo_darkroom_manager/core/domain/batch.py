"""A batch: one device's shoot, named by its date and an optional title.

Owns the batch name format, ``YYYY-MM[-DD][ title]``: reading a folder
name, writing one, and what a rename keeps.

Promises: every ``Batch`` and ``BatchDate`` that exists is valid, so its
``name`` can be created as a folder; anything else is refused with
``InvalidName``, whose message says which part is wrong. A title holds
ASCII letters, digits, spaces, hyphens and underscores only. Nothing here
reads the disk.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.filesystem.names import is_safe_name

__all__ = ["Batch", "BatchDate", "InvalidName", "NameChange"]


class InvalidName(Refusal, ValueError):
    """A device name, date or title cannot be part of a batch's path.

    The message names the part and the value given. A ``ValueError`` too,
    for the old modules that still catch one.
    """


_DATE = re.compile(r"^(\d{4})-(\d{1,2})(?:-(\d{1,2}))?$")
"""A date as a user types it: the month and day may have one digit."""

_FOLDER_NAME = re.compile(r"^(\d{4})-(\d{2})(?:-(\d{2}))?(?:\s+(.+))?$")
"""A batch folder's name: two-digit month and day, then a title."""

_TITLE = re.compile(r"^[a-zA-Z0-9_\- ]+$")


@dataclass(frozen=True, order=True)
class BatchDate:
    """When a batch was shot: a year and month, and maybe a day.

    The day is checked against 1-31 only, not against the month's length.
    """

    year: int
    month: int
    day: int | None = None

    def __post_init__(self) -> None:
        if not 0 <= self.year <= 9999:
            raise InvalidName(f"year must be exactly 4 digits, got: {self.year!r}")
        if not 1 <= self.month <= 12:
            raise InvalidName(f"month must be 01–12, got: {self.month:02d}")
        if self.day is not None and not 1 <= self.day <= 31:
            raise InvalidName(f"day must be 01–31, got: {self.day:02d}")

    @classmethod
    def parse(cls, text: str) -> BatchDate:
        """The date in *text*, ``YYYY-MM[-DD]``; surrounding spaces ignored."""
        raw = text.strip()
        match = _DATE.match(raw)
        if not match:
            raise InvalidName(f"date must be YYYY-MM[-DD], got: {raw!r}")
        year, month, day = match.groups()
        return cls(int(year), int(month), int(day) if day else None)

    def __str__(self) -> str:
        text = f"{self.year:04d}-{self.month:02d}"
        return text if self.day is None else f"{text}-{self.day:02d}"


def _title(title: str | None) -> str | None:
    """*title* stripped; ``None`` when empty; ``InvalidName`` when not allowed."""
    if title is None or not title.strip():
        return None
    title = title.strip()
    if not _TITLE.fullmatch(title):
        raise InvalidName(
            "title may only contain ASCII letters, digits, spaces, hyphens, "
            "and underscores"
        )
    return title


@dataclass(frozen=True)
class NameChange:
    """What a rename asks for; a part left ``None`` is kept.

    Args:
        date: The new date, or ``None`` to keep the batch's.
        title: The new title, or ``None`` to keep the batch's.
        drop_title: True to remove the title; refused together with one.
    """

    date: BatchDate | None = None
    title: str | None = None
    drop_title: bool = False

    def __post_init__(self) -> None:
        if self.drop_title and self.title is not None:
            raise ValueError("a title cannot be given and dropped at once")


@dataclass(frozen=True)
class Batch:
    """A batch: its device, its date and its title.

    Every part is checked when it is built: the device must be one safe
    folder name and the title a valid one, both without outer spaces.
    ``new`` (from what a user typed) strips them first; ``named`` reads a
    folder name.

    Raises:
        InvalidName: A part is not valid.
    """

    device: str
    date: BatchDate
    title: str | None = None

    def __post_init__(self) -> None:
        if not is_safe_name(self.device) or self.device != self.device.strip():
            raise InvalidName(
                "Device must be a valid folder name, not a path or reserved name"
            )
        if self.title is not None and _title(self.title) != self.title:
            raise InvalidName(f"title must not be empty or padded: {self.title!r}")

    @classmethod
    def new(cls, device: str, date: BatchDate, title: str | None = None) -> Batch:
        """A batch for *device* on *date*; spaces around names are dropped.

        Raises:
            InvalidName: The device is not one safe folder name, or the title
                holds a character a title may not.
        """
        return cls(device.strip(), date, _title(title))

    @classmethod
    def named(cls, device: str, name: str) -> Batch:
        """The batch whose folder is called *name*, under *device*.

        Raises:
            InvalidName: *name* is not ``YYYY-MM[-DD][ title]``, or a part
                of it is out of range.
        """
        raw = name.strip()
        match = _FOLDER_NAME.match(raw)
        if not match:
            raise InvalidName(
                f"Batch folder name does not match YYYY-MM[-DD][ title]: {raw!r}"
            )
        year, month, day, title = match.groups()
        date = BatchDate(int(year), int(month), int(day) if day else None)
        return cls.new(device, date, title)

    @property
    def year(self) -> str:
        """The year folder the batch belongs in, four digits."""
        return f"{self.date.year:04d}"

    @property
    def name(self) -> str:
        """The batch's folder name, ``YYYY-MM[-DD][ title]``."""
        return f"{self.date} {self.title}" if self.title else str(self.date)

    def renamed(self, change: NameChange) -> Batch:
        """This batch with *change* applied; the device never changes."""
        if change.drop_title:
            title = None
        elif change.title is not None:
            title = _title(change.title)
        else:
            title = self.title
        return Batch(self.device, change.date or self.date, title)
