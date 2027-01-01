"""Tests for whereabouts: which batches are in the showroom and archive."""

from pathlib import Path

import pytest

from photo_darkroom_manager.core.application.whereabouts import (
    AreaFolder,
    BatchWhereabouts,
    Whereabouts,
)
from photo_darkroom_manager.core.domain.archive import Archive
from photo_darkroom_manager.core.domain.darkroom import Darkroom, NoSuchFolder
from photo_darkroom_manager.core.domain.darkroom_path import darkroom_path
from photo_darkroom_manager.core.domain.showroom import Showroom

from .conftest import Areas, write

YES = AreaFolder(True)
NO = AreaFolder(False)


@pytest.fixture
def whereabouts(areas: Areas, darkroom: Darkroom) -> Whereabouts:
    return Whereabouts(darkroom, Showroom(areas.showroom), Archive(areas.archive))


def _batches(areas: Areas, *paths: str) -> None:
    for path in paths:
        (areas.darkroom / path).mkdir(parents=True)


def _by_path(whereabouts: Whereabouts) -> dict[str, BatchWhereabouts]:
    return {b.path.as_posix(): b for b in whereabouts.of_batches()}


def _devices(batch: BatchWhereabouts) -> dict[str, AreaFolder]:
    return {d.path.name: d.archive_folder for d in batch.devices}


def test_present_and_absent_in_any_letter_case(
    areas: Areas, whereabouts: Whereabouts
) -> None:
    _batches(areas, "2026/2026-10 Walk/Camera", "2026/2026-11 Lake/Camera")
    (areas.showroom / "2026" / "2026-10 WALK").mkdir(parents=True)
    (areas.archive / "2026" / "2026-10 walk" / "camera").mkdir(parents=True)

    found = _by_path(whereabouts)

    walk = found["2026/2026-10 Walk"]
    assert (walk.album, walk.archive_folder) == (YES, YES)
    assert _devices(walk) == {"Camera": YES}
    lake = found["2026/2026-11 Lake"]
    assert (lake.album, lake.archive_folder) == (NO, NO)
    assert _devices(lake) == {"Camera": NO}


def test_a_batch_is_archived_as_soon_as_one_device_is(
    areas: Areas, whereabouts: Whereabouts
) -> None:
    _batches(areas, "2026/2026-10 Walk/Camera", "2026/2026-10 Walk/Drone")
    for device in ("Drone", "Phone"):  # Phone is no longer in the darkroom
        (areas.archive / "2026" / "2026-10 Walk" / device).mkdir(parents=True)

    (walk,) = whereabouts.of_batches()

    assert walk.archive_folder == YES
    assert _devices(walk) == {"Camera": NO, "Drone": YES}
    assert walk.devices[0].path == darkroom_path("2026/2026-10 Walk/Camera")


@pytest.mark.parametrize("gone", ["showroom", "archive"])
def test_an_unreachable_area_is_unknown_and_the_other_is_answered(
    areas: Areas, whereabouts: Whereabouts, gone: str
) -> None:
    _batches(areas, "2026/2026-10 Walk/Camera")
    (areas.showroom / "2026" / "2026-10 Walk").mkdir(parents=True)
    (areas.archive / "2026" / "2026-10 Walk" / "Camera").mkdir(parents=True)
    root: Path = getattr(areas, gone)
    root.rename(root.with_name("away"))

    (walk,) = whereabouts.of_batches()

    unknown, known = walk.album, walk.archive_folder
    if gone == "archive":
        unknown, known = known, unknown
    assert unknown.there is None
    assert unknown.problem == f"the {gone} is not reachable: {root}"
    assert known == YES
    assert _devices(walk) == {"Camera": walk.archive_folder}


def test_an_area_that_is_a_file_is_unreachable(
    areas: Areas, whereabouts: Whereabouts
) -> None:
    _batches(areas, "2026/2026-10 Walk/Camera")
    areas.showroom.rmdir()
    write(areas.showroom)
    (walk,) = whereabouts.of_batches()
    assert walk.album.there is None
    assert walk.archive_folder == NO


def test_a_file_where_a_folder_should_be_is_no_folder(
    areas: Areas, whereabouts: Whereabouts
) -> None:
    _batches(areas, "2026/2026-10 Walk/Camera")
    write(areas.showroom / "2026" / "2026-10 Walk")
    write(areas.archive / "2026")
    (walk,) = whereabouts.of_batches()
    assert (walk.album, walk.archive_folder) == (NO, NO)


def test_folders_that_are_not_batches(areas: Areas, whereabouts: Whereabouts) -> None:
    _batches(
        areas,
        "2026/holiday pics",
        "misc/x",
        "2025/2026-10 Walk/Camera",  # filed under another year
        "2026/2026-10 Trip & Co/Camera",
    )

    found = _by_path(whereabouts)

    # Shown as batches, but with names the areas have no place for.
    assert sorted(found) == ["2025/2026-10 Walk", "2026/2026-10 Trip & Co"]
    for batch in found.values():
        assert batch.album.there is None
        assert batch.album.problem and "not a batch" in batch.album.problem
        assert _devices(batch) == {"Camera": batch.album}


def test_a_missing_darkroom_is_refused(areas: Areas, whereabouts: Whereabouts) -> None:
    areas.darkroom.rmdir()
    with pytest.raises(NoSuchFolder):
        whereabouts.of_batches()
