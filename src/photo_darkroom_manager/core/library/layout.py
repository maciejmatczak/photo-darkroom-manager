"""Darkroom layout: folder names, node kinds and batch naming rules.

The folder names, the kinds and the reserved device names are
``domain.darkroom``; this module maps them to the engine's node kinds.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ValidationError, field_validator
from pydantic_core import InitErrorDetails

from photo_darkroom_manager.core.domain.darkroom import (
    PHOTOS_FOLDER,
    PUBLISH_FOLDER,
    VIDEOS_FOLDER,
    folder_kind,
    is_reserved_name,
    kind_of_child,
)
from photo_darkroom_manager.core.domain.darkroom_path import darkroom_path
from photo_darkroom_manager.core.domain.folder_view import FolderKind
from photo_darkroom_manager.core.filesystem.names import is_safe_name

__all__ = [
    "PHOTOS_FOLDER",
    "PUBLISH_FOLDER",
    "VIDEOS_FOLDER",
    "BatchFolderName",
    "DarkroomBatch",
    "NodeKind",
    "child_kind",
    "folder_kind_of",
    "format_validation_error",
    "is_well_formed_id",
    "node_kind",
    "node_kind_of",
    "recognize_darkroom_batch",
    "validate_device_name",
]

NodeKind = Literal["root", "device", "year", "batch", "publish", "subfolder"]


_NODE_KINDS: dict[FolderKind, NodeKind] = {
    FolderKind.DARKROOM: "root",
    FolderKind.DEVICE: "device",
    FolderKind.YEAR: "year",
    FolderKind.BATCH: "batch",
    FolderKind.PUBLISH: "publish",
    FolderKind.BUCKET: "subfolder",
    FolderKind.SUBFOLDER: "subfolder",
}
"""The engine's kinds; an unrecognised folder is not in its tree."""

_FOLDER_KINDS: dict[NodeKind, FolderKind] = {
    "root": FolderKind.DARKROOM,
    "device": FolderKind.DEVICE,
    "year": FolderKind.YEAR,
    "batch": FolderKind.BATCH,
    "publish": FolderKind.PUBLISH,
    "subfolder": FolderKind.SUBFOLDER,
}


def node_kind_of(kind: FolderKind) -> NodeKind | None:
    """The engine's kind for the domain's *kind*; ``None``: not in the tree."""
    return _NODE_KINDS.get(kind)


def folder_kind_of(kind: NodeKind) -> FolderKind:
    """The domain's kind for the engine's *kind*; ``subfolder`` covers buckets."""
    return _FOLDER_KINDS[kind]


def child_kind(parent_kind: NodeKind, name: str) -> NodeKind | None:
    """Kind of a child folder *name* under a *parent_kind* node.

    ``None`` means the folder is not part of the tree (e.g. a year folder
    whose name has no date prefix).
    """
    return node_kind_of(kind_of_child(folder_kind_of(parent_kind), name))


def is_well_formed_id(node_id: str) -> bool:
    """True if *node_id* is ``""`` or relative POSIX parts with no traversal.

    Empty, ``.`` and ``..`` parts, backslashes and drives are malformed.
    """
    try:
        darkroom_path(node_id)
    except ValueError:
        return False
    return True


def node_kind(node_id: str) -> NodeKind | None:
    """Kind of the node *node_id* (a darkroom-relative POSIX path), from the id.

    ``None`` means the id names no library node: a folder outside the layout,
    or a malformed id (see ``is_well_formed_id``). Nothing is read from disk.
    """
    try:
        path = darkroom_path(node_id)
    except ValueError:
        return None
    return node_kind_of(folder_kind(path))


def format_validation_error(e: ValidationError) -> str:
    """Short user-facing message from a Pydantic ``ValidationError``."""
    parts = [str(err.get("msg", "")) for err in e.errors()]
    return "; ".join(parts) if parts else str(e)


_BATCH_FOLDER_PARSE_PATTERN = re.compile(r"^(\d{4})-(\d{2})(?:-(\d{2}))?(?:\s+(.+))?$")

# Title segment: ASCII letters, digits, spaces, hyphen, underscore only.
_TITLE_ALLOWED = re.compile(r"^[a-zA-Z0-9_\- ]+$")


def _batch_folder_shape_validation_error(raw: str) -> ValidationError:
    msg = "Batch folder name does not match YYYY-MM[-DD][ title]"
    details: InitErrorDetails = {
        "type": "value_error",
        "loc": (),
        "input": raw,
        "ctx": {"error": ValueError(msg)},
    }
    return ValidationError.from_exception_data("BatchFolderName", [details])


_BATCH_DATE_PATTERN = re.compile(r"^(\d{4})-(\d{1,2})(?:-(\d{1,2}))?$")


def _batch_date_shape_validation_error(raw: str) -> ValidationError:
    details: InitErrorDetails = {
        "type": "value_error",
        "loc": (),
        "input": raw,
        "ctx": {"error": ValueError(f"date must be YYYY-MM[-DD], got: {raw!r}")},
    }
    return ValidationError.from_exception_data("BatchFolderName", [details])


class BatchFolderName(BaseModel):
    """Validated darkroom batch folder name components and string form."""

    year: str
    month: str
    day: str | None = None
    name: str | None = None

    @field_validator("day", mode="before")
    @classmethod
    def coerce_empty_day(cls, v: object) -> str | None:
        if v is None:
            return None
        s = str(v).strip()
        return None if s == "" else s

    @field_validator("year")
    @classmethod
    def validate_year(cls, v: str) -> str:
        s = v.strip()
        if not s.isdigit() or len(s) != 4:
            raise ValueError(f"year must be exactly 4 digits, got: {v!r}")
        return s

    @field_validator("month")
    @classmethod
    def validate_month(cls, v: str) -> str:
        s = v.strip()
        if not s.isdigit():
            raise ValueError(f"month must be numeric, got: {v!r}")
        m = int(s)
        if not 1 <= m <= 12:
            raise ValueError(f"month must be 01–12, got: {v!r}")
        return f"{m:02d}"

    @field_validator("day")
    @classmethod
    def validate_day(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = str(v).strip()
        if not s:
            return None
        if not s.isdigit():
            raise ValueError(f"day must be numeric, got: {v!r}")
        d = int(s)
        if not 1 <= d <= 31:
            raise ValueError(f"day must be 01–31, got: {v!r}")
        return f"{d:02d}"

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = v.strip()
        if not s:
            return None
        if not _TITLE_ALLOWED.fullmatch(s):
            raise ValueError(
                "title may only contain ASCII letters, digits, spaces, hyphens, "
                "and underscores"
            )
        return s

    @property
    def folder_name(self) -> str:
        date_part = f"{self.year}-{self.month}"
        if self.day is not None:
            date_part = f"{date_part}-{self.day}"
        if self.name:
            return f"{date_part} {self.name}"
        return date_part

    @classmethod
    def from_str(cls, s: str) -> BatchFolderName:
        """Build from a folder name string; raises ``ValidationError`` if invalid."""
        raw = s.strip()
        m = _BATCH_FOLDER_PARSE_PATTERN.match(raw)
        if not m:
            raise _batch_folder_shape_validation_error(raw)
        year, month, day, name = m.group(1), m.group(2), m.group(3), m.group(4)
        return cls(year=year, month=month, day=day, name=name)

    @classmethod
    def from_date(cls, date: str, name: str | None = None) -> BatchFolderName:
        """Build from a ``YYYY-MM[-DD]`` date and a title; ``ValidationError``."""
        raw = date.strip()
        m = _BATCH_DATE_PATTERN.match(raw)
        if not m:
            raise _batch_date_shape_validation_error(raw)
        return cls(year=m.group(1), month=m.group(2), day=m.group(3), name=name)


def validate_device_name(value: str) -> str:
    """Normalize a device name that is one portable directory component.

    The OS rules are ``filesystem.names``; this adds the darkroom's own
    folder names, which a device may not take.
    """
    name = value.strip()
    if not is_safe_name(name) or is_reserved_name(name):
        raise ValueError(
            "Device must be a valid folder name, not a path or reserved name"
        )
    return name


class DarkroomBatch(BaseModel):
    device: str
    year: str
    batch: str
    batch_path: Path
    relative_subpath: Path

    @property
    def publish_dir(self) -> Path:
        return self.batch_path / PUBLISH_FOLDER

    @field_validator("year")
    @classmethod
    def validate_year(cls, v: str) -> str:
        """Validate that the year is a valid 4-digit year."""
        if not v.isdigit():
            raise ValueError(f"year must be numeric, got: {v}")
        if len(v) != 4:
            raise ValueError(f"year must be 4 digits, got: {v} (length {len(v)})")
        return v

    @field_validator("batch")
    @classmethod
    def validate_batch(cls, v: str) -> str:
        """Validate batch folder name shape (same rules as ``BatchFolderName``)."""
        try:
            BatchFolderName.from_str(v)
        except ValidationError:
            raise ValueError(
                "batch must follow format 'YYYY-MM[-DD][ title]' with month 01-12; "
                "optional day 01-31 after YYYY-MM-DD; optional space and title "
                f"(e.g. '2024-01 Batch Name', '2024-01', '2024-01-15 Trip'), got: {v!r}"
            ) from None
        return v


def recognize_darkroom_batch(darkroom_path: Path, path: Path) -> DarkroomBatch | None:
    """Recognize the darkroom batch from the path."""
    try:
        relative_path = path.relative_to(darkroom_path)
    except ValueError:
        raise ValueError(
            f"Path {path} is not a subpath of darkroom path: {darkroom_path}"
        ) from None
    parts = relative_path.parts

    try:
        device = parts[0]
        year = parts[1]
        batch = parts[2]
    except IndexError:
        return None

    if ".." in parts:
        raise ValueError("Path must not contain traversal components")
    batch_path = darkroom_path / device / year / batch

    return DarkroomBatch(
        device=device,
        year=year,
        batch=batch,
        batch_path=batch_path,
        relative_subpath=relative_path,
    )
