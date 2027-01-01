"""The archive: where a device's folder in a batch is kept for good.

Owns the archive's layout: ``YEAR/BATCH/DEVICE``, then the same subfolders,
all as in the darkroom.

Promises: a path given is a full path and depends only on what was asked and
the root; it reads and changes nothing, so the folder need not exist.
"""

from __future__ import annotations

from pathlib import Path

from photo_darkroom_manager.core.domain.batch import Batch
from photo_darkroom_manager.core.domain.darkroom import WorkFolder

__all__ = ["Archive"]


class Archive:
    """The archive at *root*, a full path."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def path_for(self, folder: WorkFolder) -> Path:
        """Where *folder* goes: its device's place, then the same subfolders."""
        device_folder = folder.device_folder
        return self.path_for_batch(device_folder.batch).joinpath(
            device_folder.device, *folder.subfolder.parts
        )

    def path_for_batch(self, batch: Batch) -> Path:
        """What holds the archived device folders of *batch*."""
        return self.root / batch.year / batch.name
