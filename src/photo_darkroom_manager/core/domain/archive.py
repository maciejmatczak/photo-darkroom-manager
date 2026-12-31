"""The archive: where a batch, or a folder in one, is kept for good.

Owns the archive's layout: the batch first, ``YEAR/BATCH/DEVICE``, then
the same subfolders as in the darkroom.

Promises: ``path_for`` is a full path and depends only on the folder and
the root; it reads and changes nothing, so the folder need not exist.
"""

from __future__ import annotations

from pathlib import Path

from photo_darkroom_manager.core.domain.darkroom import BatchFolder

__all__ = ["Archive"]


class Archive:
    """The archive at *root*, a full path."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def path_for(self, folder: BatchFolder) -> Path:
        """Where *folder* goes: its batch's place, then the same subfolders."""
        batch = folder.batch
        return self.root.joinpath(
            batch.year, batch.name, batch.device, *folder.subfolder.parts
        )
