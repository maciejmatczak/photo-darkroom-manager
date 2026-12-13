"""Tests for where a batch goes in the showroom."""

from pathlib import Path

from photo_darkroom_manager.core.domain.batch import Batch, BatchDate
from photo_darkroom_manager.core.domain.showroom import Showroom


def test_the_showroom_is_batch_first(tmp_path: Path) -> None:
    batch = Batch("Camera", BatchDate(2026, 10), "Walk")
    assert Showroom(tmp_path).path_for(batch) == tmp_path / "2026/2026-10 Walk/Camera"
    assert list(tmp_path.iterdir()) == []


def test_devices_of_one_batch_have_their_own_folders(tmp_path: Path) -> None:
    showroom = Showroom(tmp_path)
    date = BatchDate(2026, 10)
    assert showroom.path_for(Batch("Camera", date)) != showroom.path_for(
        Batch("Phone", date)
    )
