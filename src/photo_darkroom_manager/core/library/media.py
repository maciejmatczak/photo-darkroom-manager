"""Media file kinds and the untidy check.

The kinds are ``domain.media``; the untidy check stays here until tidy
moves to ``domain.tidy_recipe`` (its sidecar fix lands on ``dev`` first).
"""

from __future__ import annotations

from pathlib import Path

from photo_darkroom_manager.core.domain.media import (
    IMAGE_EXTENSIONS,
    PHOTO_EXTENSIONS,
    RAW_IMAGE_EXTENSIONS,
    VIDEO_EXTENSIONS,
    is_photo,
    is_video,
)
from photo_darkroom_manager.core.library.layout import (
    PHOTOS_FOLDER,
    PUBLISH_FOLDER,
    VIDEOS_FOLDER,
)

__all__ = [
    "ALL_IMAGE_EXTENSIONS",
    "PHOTO_EXTENSIONS",
    "RAW_IMAGE_EXTENSIONS",
    "VIDEO_EXTENSIONS",
    "collect_files_to_tidy",
    "is_file_a_photo",
    "is_file_a_video",
    "is_untidy",
]

ALL_IMAGE_EXTENSIONS = IMAGE_EXTENSIONS
is_file_a_photo = is_photo
is_file_a_video = is_video


def _collect_files_to_tidy(folder: Path) -> tuple[list[Path], list[Path]]:
    """Collect misplaced photos and videos in a single directory.

    Groups files by stem so sidecars move together. Uses correct-state predicate:
    photos belong in PHOTOS/, videos in VIDEOS/.
    """
    seen_stems: set[str] = set()
    photo_paths: list[Path] = []
    video_paths: list[Path] = []

    try:
        items = folder.iterdir()
    except PermissionError:
        return [], []

    for item in items:
        if not item.is_file():
            continue
        stem = item.name.split(".")[0]
        if stem in seen_stems:
            continue
        seen_stems.add(stem)

        all_related = list(folder.glob(f"{stem}.*"))
        suffixes = [f.name.split(".", 1)[-1] for f in all_related]

        if (
            is_file_a_photo(suffixes)
            and not is_file_a_video(suffixes)
            and folder.name != PHOTOS_FOLDER
        ):
            photo_paths.extend(all_related)
        elif (
            is_file_a_video(suffixes)
            and not is_file_a_photo(suffixes)
            and folder.name != VIDEOS_FOLDER
        ):
            video_paths.extend(all_related)

    return photo_paths, video_paths


def collect_files_to_tidy(
    folder_path: Path, *, recursive: bool = False
) -> tuple[list[Path], list[Path]]:
    """Collect misplaced photos and videos under folder_path.

    Skips PUBLISH/ entirely. When recursive=True, walks all subdirectories.
    """
    if PUBLISH_FOLDER in folder_path.parts:
        return [], []

    photo_paths, video_paths = _collect_files_to_tidy(folder_path)

    if recursive:
        try:
            children = sorted(folder_path.iterdir())
        except PermissionError:
            return photo_paths, video_paths
        for child in children:
            if child.is_dir() and child.name != PUBLISH_FOLDER:
                p, v = collect_files_to_tidy(child, recursive=True)
                photo_paths.extend(p)
                video_paths.extend(v)

    return photo_paths, video_paths


def is_untidy(folder: Path) -> bool:
    """True if *folder* itself holds misplaced photos or videos."""
    try:
        photos, videos = collect_files_to_tidy(folder)
    except OSError:
        return False
    return bool(photos or videos)
