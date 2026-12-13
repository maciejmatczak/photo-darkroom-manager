"""Library checks several actions share: roots, batches.

Batches are read by ``domain.darkroom``.
"""

from __future__ import annotations

from pathlib import Path

from photo_darkroom_manager.core.domain.darkroom import (
    BatchFolder,
    Darkroom,
    NotABatch,
    OutsideDarkroom,
)

from ._base import ActionRefusedError


def require_available_roots(**roots: Path) -> None:
    """Refuse when a library root is not a folder, e.g. an unplugged drive.

    Actions check their roots when they prepare: a root validated earlier may
    be gone by now.

    Args:
        roots: The roots the action needs, by name (``darkroom=...``).

    Raises:
        ActionRefusedError: The first root that is not a folder, named.
    """
    for name, root in roots.items():
        if not root.is_dir():
            raise ActionRefusedError(
                f"{name.capitalize()} folder is not available: {root}"
            )


def batch_folder_at(darkroom_root: Path, path: Path, refusal: str) -> BatchFolder:
    """The batch folder at *path*, read by ``domain.darkroom``.

    Raises:
        ActionRefusedError: *path* is not a batch or a folder in one; the
            message is *refusal*.
    """
    darkroom = Darkroom(darkroom_root)
    try:
        return darkroom.folder_at(darkroom.id_of(path))
    except (NotABatch, OutsideDarkroom):
        raise ActionRefusedError(refusal) from None


def is_batch_folder(darkroom_root: Path, path: Path) -> bool:
    """True if *path* sits where a batch does: ``DEVICE/YEAR/BATCH``."""
    try:
        return len(path.relative_to(darkroom_root).parts) == 3
    except ValueError:
        return False
