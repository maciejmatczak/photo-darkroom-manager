"""The showroom: albums of published files, and which one a batch goes to.

Owns the showroom's layout, ``YEAR/ALBUM``, which is browsed as folders and
read by Immich. An album is named after its batch, so the batches of several
devices with the same name share one album, with no folder per device.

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
        """The album *batch*'s published files go to."""
        return self.root / batch.year / batch.name
