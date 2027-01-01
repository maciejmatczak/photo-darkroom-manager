"""Tests for where a batch goes in the showroom."""

from pathlib import Path

from photo_darkroom_manager.core.domain.batch import Batch, BatchDate
from photo_darkroom_manager.core.domain.showroom import Showroom


def test_an_album_is_named_after_its_batch(tmp_path: Path) -> None:
    batch = Batch("Camera", BatchDate(2026, 10), "Walk")
    assert Showroom(tmp_path).path_for(batch) == tmp_path / "2026/2026-10 Walk"
    assert list(tmp_path.iterdir()) == []


def test_devices_with_the_same_batch_share_an_album(tmp_path: Path) -> None:
    showroom = Showroom(tmp_path)
    date = BatchDate(2026, 10)
    assert showroom.path_for(Batch("Camera", date)) == showroom.path_for(
        Batch("Phone", date)
    )
