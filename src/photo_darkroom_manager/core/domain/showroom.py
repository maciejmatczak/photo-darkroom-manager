"""The showroom: where a batch's published files go, batch first.

Owns the showroom's layout, ``YEAR/BATCH/DEVICE``, which Immich reads.

Promises: ``path_for`` is a full path and depends only on the batch and
the root; it reads and changes nothing, so the folder need not exist.
"""

from __future__ import annotations

from pathlib import Path

from photo_darkroom_manager.core.domain.batch import Batch

__all__ = ["Showroom"]


class Showroom:
    """The showroom at *root*, a full path."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def path_for(self, batch: Batch) -> Path:
        """The folder *batch*'s published files go to."""
        return self.root / batch.year / batch.name / batch.device
