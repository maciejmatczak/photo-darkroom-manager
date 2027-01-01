"""Media: what a photo, a video, a sidecar and any other file are.

The one place that knows the extension lists and how the files of one
folder group into things; counts and tidy both ask it. A file's name is
everything before its last dot, compared by the same-name rule.

- A photo is the image files with one name in one folder, in any format:
  ``A.raf`` and ``A.jpg`` are one photo. A video is the same with video
  files. A photo and a video with one name are two things.
- A sidecar is any other file whose name starts with a photo's or video's
  name plus a dot (``A.xmp``, ``A.raf.dop``); the longest such name wins.
  One named after a whole file (``A.mov.xmp``) goes with that file; a plain
  one (``A.xmp``) goes with the photo before the video.
- Every other file is just that.

Promises: extensions are compared ignoring letter case; a file is never
read, only its name looked at; every file given is in exactly one photo,
video or the others; the same files give the same grouping, in any order.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum
from pathlib import Path, PurePath

from photo_darkroom_manager.core.filesystem.names import name_key

__all__ = [
    "IMAGE_EXTENSIONS",
    "VIDEO_EXTENSIONS",
    "FolderMedia",
    "Medium",
    "MediaKind",
    "group_files",
    "is_image",
    "is_media",
    "media_in",
]

IMAGE_EXTENSIONS = frozenset(
    {
        # developed
        *("jpg", "jpeg", "png", "heic", "heif", "hif", "tif", "tiff"),
        *("webp", "avif", "jxl"),
        # raw
        *("arw", "cr2", "cr3", "nef", "orf", "dng", "raf", "rw2", "pef", "crw"),
        *("nrw", "srw", "rwl", "3fr", "fff", "iiq", "x3f", "gpr", "sr2", "srf"),
        "mrw",
    }
)
"""Files that hold a picture; only these make a photo. All formats are equal."""

VIDEO_EXTENSIONS = frozenset(
    {"mp4", "mov", "avi", "mkv", "webm", "m4v", "mts", "m2ts", "3gp", "mxf", "insv"}
)


class MediaKind(Enum):
    PHOTO = "photo"
    VIDEO = "video"


@dataclass(frozen=True)
class Medium:
    """One photo or video of a folder: the files that belong together.

    Args:
        kind: Photo or video.
        media_files: Its image or video files; at least one.
        sidecars: The files that describe it and move along with it.
    """

    kind: MediaKind
    media_files: tuple[Path, ...]
    sidecars: tuple[Path, ...] = ()

    @property
    def files(self) -> tuple[Path, ...]:
        """All its files, sidecars first: the order they are moved in."""
        return self.sidecars + self.media_files


@dataclass(frozen=True)
class FolderMedia:
    """The files of one folder, grouped; photos and videos are by name.

    Args:
        photos: The photos.
        videos: The videos.
        others: Files that belong to no photo or video.
    """

    photos: tuple[Medium, ...] = ()
    videos: tuple[Medium, ...] = ()
    others: tuple[Path, ...] = ()


def _extension(file: PurePath) -> str:
    return file.suffix.lstrip(".").lower()


def _kind_of(file: PurePath) -> MediaKind | None:
    extension = _extension(file)
    if extension in IMAGE_EXTENSIONS:
        return MediaKind.PHOTO
    if extension in VIDEO_EXTENSIONS:
        return MediaKind.VIDEO
    return None


def is_image(file: PurePath) -> bool:
    """True if *file*'s last extension is an image file's."""
    return _kind_of(file) is MediaKind.PHOTO


def is_media(file: PurePath) -> bool:
    """True if *file*'s last extension is an image or a video file's."""
    return _kind_of(file) is not None


_Thing = tuple[MediaKind, str]
"""A photo or video of a folder: its kind and the key of its name."""


def _owner(
    file: PurePath,
    by_whole_name: dict[str, _Thing],
    by_name: dict[str, _Thing],
) -> _Thing | None:
    """The photo or video the sidecar *file* is named after: the longest
    name that starts its own, followed by a dot."""
    key = name_key(file.name)
    for end in range(len(key) - 1, 0, -1):
        if key[end] == ".":
            start = key[:end]
            owner = by_whole_name.get(start) or by_name.get(start)
            if owner is not None:
                return owner
    return None


def group_files(files: Iterable[Path]) -> FolderMedia:
    """Group the files of **one folder** into photos, videos and others."""
    media: dict[_Thing, list[Path]] = {}
    rest: list[Path] = []
    for file in sorted(files, key=lambda f: f.name):
        kind = _kind_of(file)
        if kind is None:
            rest.append(file)
        else:
            media.setdefault((kind, name_key(file.stem)), []).append(file)

    by_whole_name = {name_key(f.name): thing for thing, fs in media.items() for f in fs}
    by_name: dict[str, _Thing] = {}
    # A photo is entered last, so it wins a name it shares with a video.
    for thing in sorted(media, key=lambda t: t[0] is MediaKind.PHOTO):
        by_name[thing[1]] = thing

    sidecars: dict[_Thing, list[Path]] = {}
    others: list[Path] = []
    for file in rest:
        owner = _owner(file, by_whole_name, by_name)
        if owner is None:
            others.append(file)
        else:
            sidecars.setdefault(owner, []).append(file)

    things = [
        Medium(thing[0], tuple(found), tuple(sidecars.get(thing, ())))
        for thing, found in media.items()
    ]
    return FolderMedia(
        tuple(t for t in things if t.kind is MediaKind.PHOTO),
        tuple(t for t in things if t.kind is MediaKind.VIDEO),
        tuple(others),
    )


def media_in(folder: Path) -> FolderMedia:
    """The files directly in *folder*, grouped.

    Raises:
        OSError: *folder* cannot be listed.
    """
    return group_files(item for item in folder.iterdir() if item.is_file())
