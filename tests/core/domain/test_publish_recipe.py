"""Tests for the publish recipe: new, already there, clashes, left alone."""

from pathlib import Path

import pytest

from photo_darkroom_manager.core.domain.batch import Batch, BatchDate, DeviceFolder
from photo_darkroom_manager.core.domain.darkroom import Darkroom
from photo_darkroom_manager.core.domain.darkroom_path import darkroom_path
from photo_darkroom_manager.core.domain.move import Move
from photo_darkroom_manager.core.domain.publish_recipe import (
    PublishClash,
    PublishRecipe,
)
from photo_darkroom_manager.core.domain.showroom import Showroom
from photo_darkroom_manager.core.filesystem.content import size_and_date

WALK = Batch(BatchDate(2026, 10), "Walk")
CAMERA = DeviceFolder(WALK, "Camera")
PUBLISH = "2026/2026-10 Walk/Camera/PUBLISH"


@pytest.fixture
def recipe(tmp_path: Path) -> PublishRecipe:
    return PublishRecipe(Darkroom(tmp_path / "dr"), Showroom(tmp_path / "sr"))


def _write(folder: Path, name: str, content: bytes = b"x") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(content)
    return folder / name


def test_no_publish_folder_is_an_empty_plan(recipe: PublishRecipe) -> None:
    plan = recipe.plan(CAMERA)
    assert plan.new == plan.already_there == plan.clashes == plan.left_alone == ()
    assert plan.showroom_path == recipe.showroom.path_for(WALK)


def test_files_are_sorted_by_what_the_showroom_holds(
    tmp_path: Path, recipe: PublishRecipe
) -> None:
    publish = tmp_path / "dr" / PUBLISH
    target = recipe.showroom.path_for(WALK)
    fresh = _write(publish, "new.jpg")
    same = _write(publish, "same.jpg", b"one")
    other = _write(publish, "other.jpg", b"ours")
    _write(target, "SAME.JPG", b"one")
    _write(target, "other.jpg", b"theirs")
    plan = recipe.plan(CAMERA)
    assert plan.new == (Move(fresh, target / "new.jpg"),)
    assert plan.already_there == (Move(same, target / "SAME.JPG"),)
    assert plan.clashes == (
        PublishClash(
            darkroom_path(f"{PUBLISH}/other.jpg"),
            "other.jpg",
            target / "other.jpg",
            size_and_date(other),
            size_and_date(target / "other.jpg"),
        ),
    )
    assert other.read_bytes() == b"ours"


def test_a_replacing_move_writes_over_the_showroom_file(
    tmp_path: Path, recipe: PublishRecipe
) -> None:
    theirs = size_and_date(_write(tmp_path / "sr", "A.jpg"))
    clash = PublishClash(
        darkroom_path(f"{PUBLISH}/a.jpg"),
        "a.jpg",
        tmp_path / "sr" / "A.jpg",
        theirs,
        theirs,
    )
    assert clash.replacing(recipe.darkroom) == Move(
        tmp_path / "dr" / PUBLISH / "a.jpg",
        tmp_path / "sr" / "A.jpg",
        replace=True,
        replacing=theirs,
    )


def test_subfolders_are_left_alone(tmp_path: Path, recipe: PublishRecipe) -> None:
    (tmp_path / "dr" / PUBLISH / "extra").mkdir(parents=True)
    _write(tmp_path / "dr" / PUBLISH, "a.jpg")
    plan = recipe.plan(CAMERA)
    assert len(plan.new) == 1
    ((alone),) = plan.left_alone
    assert alone.file == darkroom_path(f"{PUBLISH}/extra")
