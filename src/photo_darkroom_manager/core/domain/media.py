"""Media: which files are photos, videos or images, told by their extension.

Promises: extensions are compared ignoring letter case; a file is never
read, only its name looked at; anything not listed is neither a photo nor
a video.
"""

from __future__ import annotations

from collections.abc import Iterable
from enum import Enum
from pathlib import PurePath

__all__ = [
    "IMAGE_EXTENSIONS",
    "PHOTO_EXTENSIONS",
    "RAW_IMAGE_EXTENSIONS",
    "VIDEO_EXTENSIONS",
    "MediaKind",
    "is_image",
    "is_photo",
    "is_video",
    "kind_of",
]

PHOTO_EXTENSIONS = frozenset({"jpg", "jpeg", "png", "heic", "heif", "tif", "tiff"})
"""Photos as tidy, see and cull count them; raw files are not among them."""

VIDEO_EXTENSIONS = frozenset({"mp4", "mov", "avi", "mkv", "webm"})

RAW_IMAGE_EXTENSIONS = frozenset(
    {"arw", "cr2", "cr3", "nef", "orf", "dng", "raf", "rw2", "pef"}
)

IMAGE_EXTENSIONS = PHOTO_EXTENSIONS | RAW_IMAGE_EXTENSIONS
"""Anything an image viewer opens: photos and raw files."""


class MediaKind(Enum):
    PHOTO = "photo"
    VIDEO = "video"


def is_photo(extensions: Iterable[str]) -> bool:
    """True if any of *extensions* (without the dot) is a photo's."""
    return any(extension.lower() in PHOTO_EXTENSIONS for extension in extensions)


def is_video(extensions: Iterable[str]) -> bool:
    """True if any of *extensions* (without the dot) is a video's."""
    return any(extension.lower() in VIDEO_EXTENSIONS for extension in extensions)


def _extension(file: PurePath) -> str:
    return file.suffix.lstrip(".").lower()


def kind_of(file: PurePath) -> MediaKind | None:
    """Photo or video by *file*'s last extension; ``None`` for anything else."""
    extension = _extension(file)
    if extension in PHOTO_EXTENSIONS:
        return MediaKind.PHOTO
    if extension in VIDEO_EXTENSIONS:
        return MediaKind.VIDEO
    return None


def is_image(file: PurePath) -> bool:
    """True if *file*'s last extension is a photo's or a raw file's."""
    return _extension(file) in IMAGE_EXTENSIONS
