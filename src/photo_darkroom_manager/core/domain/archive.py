"""The archive: where the folders of a batch are kept for good.

Owns the archive's layout: ``YEAR/BATCH``, then the folders in the batch, a
device's or a project's, all as in the darkroom.

Promises: a path given is a full path and depends only on what was asked and
the root; it reads and changes nothing, so the folder need not exist.
"""

from __future__ import annotations

from pathlib import Path

from photo_darkroom_manager.core.domain.batch import Batch
from photo_darkroom_manager.core.domain.darkroom import BatchPart

__all__ = ["Archive"]


class Archive:
    """The archive at *root*, a full path."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def path_for(self, part: BatchPart) -> Path:
        """Where *part* goes: the same path inside its batch."""
        return self.path_for_batch(part.batch).joinpath(*part.inside.parts)

    def path_for_batch(self, batch: Batch) -> Path:
        """What holds the archived folders of *batch*."""
        return self.root / batch.year / batch.name
