"""Tests for what lies in a batch but in no device's folder."""

from pathlib import Path

from photo_darkroom_manager.core.domain.darkroom import Darkroom
from photo_darkroom_manager.core.domain.darkroom_path import darkroom_path
from photo_darkroom_manager.core.domain.no_device import without_device

WALK = darkroom_path("2026/2026-10 Walk")


def _found(root: Path) -> list[tuple[str, str]]:
    return [
        (left.file.as_posix(), left.reason)
        for left in without_device(Darkroom(root), WALK)
    ]


def test_device_folders_are_not_named(tmp_path: Path) -> None:
    (tmp_path / WALK / "Camera" / "PHOTOS").mkdir(parents=True)
    (tmp_path / WALK / "Camera" / "a.jpg").write_text("x")
    assert _found(tmp_path) == []


def test_loose_files_and_misplaced_folders_are(tmp_path: Path) -> None:
    (tmp_path / WALK / "publish").mkdir(parents=True)
    (tmp_path / WALK / "a.jpg").write_text("x")
    assert _found(tmp_path) == [
        (
            "2026/2026-10 Walk",
            "1 file directly in the batch: move it into a device's folder",
        ),
        (
            "2026/2026-10 Walk/publish",
            "directly in the batch: it belongs in a device's folder",
        ),
    ]
