"""Tests for where a batch and the folders in it go in the archive."""

from pathlib import Path, PurePosixPath

from photo_darkroom_manager.core.domain.archive import Archive
from photo_darkroom_manager.core.domain.batch import Batch, BatchDate
from photo_darkroom_manager.core.domain.darkroom import BatchPart

TRIP = Batch(BatchDate(2024, 5, 1), "Trip")


def test_a_device_folder_keeps_its_place_in_the_batch(tmp_path: Path) -> None:
    archive = Archive(tmp_path)
    assert archive.path_for_batch(TRIP) == tmp_path / "2024" / "2024-05-01 Trip"
    assert archive.path_for(BatchPart(TRIP, PurePosixPath("Phone"))) == (
        tmp_path / "2024" / "2024-05-01 Trip" / "Phone"
    )


def test_a_subfolder_keeps_its_place_below_the_device(tmp_path: Path) -> None:
    part = BatchPart(TRIP, PurePosixPath("Phone/Selects/Day1"))
    assert Archive(tmp_path).path_for(part) == (
        tmp_path / "2024" / "2024-05-01 Trip" / "Phone" / "Selects" / "Day1"
    )
    assert list(tmp_path.iterdir()) == []
