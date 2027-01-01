"""Tests for where a batch and its devices' folders go in the archive."""

from pathlib import Path, PurePosixPath

from photo_darkroom_manager.core.domain.archive import Archive
from photo_darkroom_manager.core.domain.batch import Batch, BatchDate, DeviceFolder
from photo_darkroom_manager.core.domain.darkroom import WorkFolder

TRIP = Batch(BatchDate(2024, 5, 1), "Trip")
PHONE = DeviceFolder(TRIP, "Phone")


def test_a_device_folder_keeps_its_place_in_the_batch(tmp_path: Path) -> None:
    archive = Archive(tmp_path)
    assert archive.path_for_batch(TRIP) == tmp_path / "2024" / "2024-05-01 Trip"
    assert archive.path_for(WorkFolder(PHONE)) == (
        tmp_path / "2024" / "2024-05-01 Trip" / "Phone"
    )


def test_a_subfolder_keeps_its_place_below_the_device(tmp_path: Path) -> None:
    folder = WorkFolder(PHONE, PurePosixPath("Selects/Day1"))
    assert Archive(tmp_path).path_for(folder) == (
        tmp_path / "2024" / "2024-05-01 Trip" / "Phone" / "Selects" / "Day1"
    )
    assert list(tmp_path.iterdir()) == []
