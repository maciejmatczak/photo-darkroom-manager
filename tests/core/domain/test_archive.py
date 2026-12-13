"""Tests for where a batch, or a folder in one, goes in the archive."""

from pathlib import Path, PurePosixPath

from photo_darkroom_manager.core.domain.archive import Archive
from photo_darkroom_manager.core.domain.batch import Batch, BatchDate
from photo_darkroom_manager.core.domain.darkroom import BatchFolder

WALK = Batch("Phone", BatchDate(2024, 5, 1), "Trip")


def test_a_batch_goes_batch_first(tmp_path: Path) -> None:
    assert Archive(tmp_path).path_for(BatchFolder(WALK)) == (
        tmp_path / "2024" / "2024-05-01 Trip" / "Phone"
    )


def test_a_subfolder_keeps_its_place_below_the_batch(tmp_path: Path) -> None:
    folder = BatchFolder(WALK, PurePosixPath("Selects/Day1"))
    assert Archive(tmp_path).path_for(folder) == (
        tmp_path / "2024" / "2024-05-01 Trip" / "Phone" / "Selects" / "Day1"
    )
    assert list(tmp_path.iterdir()) == []
