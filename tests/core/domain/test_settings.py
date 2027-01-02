"""Tests for the settings and their problems."""

from dataclasses import replace
from pathlib import Path

import pytest

from photo_darkroom_manager.core.domain.batch import InvalidName
from photo_darkroom_manager.core.domain.device_names import DeviceNames
from photo_darkroom_manager.core.domain.settings import (
    AreaUnreachable,
    Settings,
    TransferKind,
    require_reachable,
)


def _settings(tmp_path: Path, darkroom: str, showroom: str, archive: str) -> Settings:
    return Settings(tmp_path / darkroom, tmp_path / showroom, tmp_path / archive)


def test_separate_areas_with_a_darkroom_have_no_problems(tmp_path: Path) -> None:
    (tmp_path / "dr").mkdir()
    settings = _settings(tmp_path, "dr", "sr", "ar")
    assert settings.problems() == {}
    assert settings.transfer is TransferKind.BUILTIN


def test_an_unreachable_showroom_is_not_a_problem(tmp_path: Path) -> None:
    (tmp_path / "dr").mkdir()
    assert _settings(tmp_path, "dr", "offline/sr", "offline/ar").problems() == {}


def test_a_missing_darkroom_is_a_problem(tmp_path: Path) -> None:
    (tmp_path / "file").write_bytes(b"")
    assert (
        "does not exist" in _settings(tmp_path, "dr", "sr", "ar").problems()["darkroom"]
    )
    assert (
        "not a folder" in _settings(tmp_path, "file", "sr", "ar").problems()["darkroom"]
    )


def test_overlapping_areas_are_problems(tmp_path: Path) -> None:
    (tmp_path / "dr").mkdir()
    settings = _settings(tmp_path, "dr", "dr/sr", "dr")
    assert settings.problems() == {
        "showroom": "inside the darkroom",
        "archive": "the same folder as the darkroom",
    }


def test_an_area_holding_the_darkroom_is_named(tmp_path: Path) -> None:
    (tmp_path / "all" / "dr").mkdir(parents=True)
    problems = _settings(tmp_path, "all/dr", "all", "ar").problems()
    assert problems == {"darkroom": "inside the showroom"}


def test_an_area_that_is_not_a_folder_is_unreachable(tmp_path: Path) -> None:
    require_reachable("showroom", tmp_path)
    with pytest.raises(AreaUnreachable, match="showroom") as refused:
        require_reachable("showroom", tmp_path / "offline")
    assert refused.value.area == "showroom"


def test_the_rclone_transfer_is_a_problem_until_it_is_built(tmp_path: Path) -> None:
    roots = [tmp_path / name for name in ("darkroom", "showroom", "archive")]
    for root in roots:
        root.mkdir()
    darkroom, showroom, archive = roots
    settings = Settings(darkroom, showroom, archive, transfer=TransferKind.RCLONE)
    assert list(settings.problems()) == ["transfer"]
    assert "set transfer to builtin" in settings.problems()["transfer"]


def test_a_new_device_joins_the_named_ones(tmp_path: Path) -> None:
    settings = replace(
        _settings(tmp_path, "dr", "sr", "ar"), devices=DeviceNames("Camera")
    )
    added = settings.with_devices_added(["Drone"])
    assert added == replace(settings, devices=DeviceNames("Camera, Drone"))
    assert added.with_devices_added(["drone"]) is added


@pytest.mark.parametrize("devices", [None, DeviceNames(",")])
def test_a_first_device_is_never_added_unasked(
    tmp_path: Path, devices: DeviceNames | None
) -> None:
    settings = replace(_settings(tmp_path, "dr", "sr", "ar"), devices=devices)
    assert settings.with_devices_added(["Drone"]) is settings


def test_a_list_that_cannot_be_read_gets_no_device(tmp_path: Path) -> None:
    settings = replace(
        _settings(tmp_path, "dr", "sr", "ar"), devices=DeviceNames("a:b")
    )
    with pytest.raises(InvalidName):
        settings.with_devices_added(["Drone"])
