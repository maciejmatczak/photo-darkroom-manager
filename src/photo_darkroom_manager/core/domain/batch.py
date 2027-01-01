"""A batch: one event, named by its date and an optional title; and a device
folder, one device's part of it.

Owns the batch name format, ``YYYY-MM[-DD][ title]``: reading a folder
name, writing one, and what a rename keeps; and what a device may be called.

Promises: every ``Batch``, ``BatchDate`` and ``DeviceFolder`` that exists is
valid, so its name can be created as a folder; anything else is refused with
``InvalidName``, which says which part is wrong (``part``) and why, in
words fit to be read next to where that part was typed. A title holds
letters of any language, digits, spaces, hyphens and underscores only. A
title that is typed is written in composed Unicode form (NFC), so the same
title always makes the same name; one read from a folder keeps the form it
has there, so ``name`` still finds that folder. Nothing here reads the disk.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal

from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.filesystem.names import is_safe_name

__all__ = [
    "DEVICE_NAME_RULE",
    "Batch",
    "BatchDate",
    "DeviceFolder",
    "InvalidName",
    "NameChange",
    "NamePart",
    "require_device_name",
]

NamePart = Literal["device", "date", "title"]
"""What a batch's path is made of; one of these is wrong."""

DEVICE_NAME_RULE = (
    "a device's name must work as a folder's name: none of "
    '\\ / : * ? " < > |, no dot at the end, and not PUBLISH, PHOTOS, VIDEOS '
    "or a name Windows keeps, like CON"
)


class InvalidName(Refusal):
    """A device name, date or title cannot be part of a batch's path.

    Args:
        part: Which of the three is wrong.
        message: Why, in words a user can read.
    """

    def __init__(self, part: NamePart, message: str) -> None:
        super().__init__(message)
        self.part: NamePart = part


_DATE = re.compile(r"^(\d{4})-(\d{1,2})(?:-(\d{1,2}))?$")
"""A date as a user types it: the month and day may have one digit."""

_FOLDER_NAME = re.compile(r"^(\d{4})-(\d{2})(?:-(\d{2}))?(?:\s+(.+))?$")
"""A batch folder's name: two-digit month and day, then a title."""


def _fits_title(character: str) -> bool:
    """True for a letter, an accent on one (as in NFD), a digit, or ``_- ``."""
    return character in "_- " or unicodedata.category(character) in {
        *("Lu", "Ll", "Lt", "Lm", "Lo"),
        *("Mn", "Mc"),
        "Nd",
    }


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
            raise InvalidName("date", f"the year must have 4 digits, not {self.year}")
        if not 1 <= self.month <= 12:
            raise InvalidName("date", f"the month must be 01 to 12, not {self.month}")
        if self.day is not None and not 1 <= self.day <= 31:
            raise InvalidName("date", f"the day must be 01 to 31, not {self.day}")

    @classmethod
    def parse(cls, text: str) -> BatchDate:
        """The date in *text*, ``YYYY-MM[-DD]``; surrounding spaces ignored."""
        raw = text.strip()
        match = _DATE.match(raw)
        if not match:
            raise InvalidName(
                "date", "write the date as YYYY-MM-DD, or YYYY-MM for a month"
            )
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
    if not all(_fits_title(c) for c in title):
        raise InvalidName(
            "title",
            "a title can hold only letters, digits, spaces, hyphens and underscores",
        )
    return title


def _typed_title(title: str | None) -> str | None:
    """``_title`` of what a user typed, in composed Unicode form."""
    checked = _title(title)
    return None if checked is None else unicodedata.normalize("NFC", checked)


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
    """A batch: one event, of all devices; its date and its title.

    Every part is checked when it is built: the title must be a valid one,
    without outer spaces. ``new`` (from what a user typed) strips them first;
    ``named`` reads a folder name.

    Raises:
        InvalidName: A part is not valid.
    """

    date: BatchDate
    title: str | None = None

    def __post_init__(self) -> None:
        if self.title is not None and _title(self.title) != self.title:
            raise InvalidName(
                "title", f"a title must not be empty or padded: {self.title!r}"
            )
        # The parts are fine, so only the length can be wrong.
        if not is_safe_name(self.name):
            raise InvalidName("title", "the title is too long for a folder's name")

    @classmethod
    def new(cls, date: BatchDate, title: str | None = None) -> Batch:
        """A batch on *date*; spaces around the title are dropped.

        Raises:
            InvalidName: The title holds a character a title may not.
        """
        return cls(date, _typed_title(title))

    @classmethod
    def named(cls, name: str) -> Batch:
        """The batch whose folder is called *name*.

        Raises:
            InvalidName: *name* is not ``YYYY-MM[-DD][ title]``, or a part
                of it is out of range.
        """
        raw = name.strip()
        match = _FOLDER_NAME.match(raw)
        if not match:
            raise InvalidName(
                "date",
                f"Batch folder name does not match YYYY-MM[-DD][ title]: {raw!r}",
            )
        year, month, day, title = match.groups()
        date = BatchDate(int(year), int(month), int(day) if day else None)
        return cls(date, _title(title))

    @property
    def year(self) -> str:
        """The year folder the batch belongs in, four digits."""
        return f"{self.date.year:04d}"

    @property
    def name(self) -> str:
        """The batch's folder name, ``YYYY-MM[-DD][ title]``."""
        return f"{self.date} {self.title}" if self.title else str(self.date)

    def renamed(self, change: NameChange) -> Batch:
        """This batch with *change* applied.

        A title that differs from this one only in Unicode form is the same
        title, and keeps the form it has.
        """
        if change.drop_title:
            title = None
        elif change.title is not None:
            title = _typed_title(change.title)
            if title == _typed_title(self.title):
                title = self.title
        else:
            title = self.title
        return Batch(change.date or self.date, title)


def require_device_name(name: str) -> None:
    """Refuse a *name* that is not one safe folder name without outer spaces.

    Names the darkroom keeps for its own folders are ``darkroom``'s to refuse.

    Raises:
        InvalidName: It is not one.
    """
    if not name.strip():
        raise InvalidName("device", "give the device a name")
    if not is_safe_name(name) or name != name.strip():
        raise InvalidName("device", DEVICE_NAME_RULE)


@dataclass(frozen=True)
class DeviceFolder:
    """One device's part of a batch: where its photos and videos are worked on.

    Args:
        batch: The batch it is in.
        device: The device's name, which is the folder's: one safe folder
            name, without outer spaces.

    Raises:
        InvalidName: The device's name is not one.
    """

    batch: Batch
    device: str

    def __post_init__(self) -> None:
        require_device_name(self.device)
