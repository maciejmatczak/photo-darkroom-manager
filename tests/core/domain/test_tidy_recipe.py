"""Tests for the tidy recipe: what is untidy, and where each file goes."""

from pathlib import Path

import pytest

from photo_darkroom_manager.core.domain.darkroom import Darkroom
from photo_darkroom_manager.core.domain.darkroom_path import darkroom_path
from photo_darkroom_manager.core.domain.move import Move
from photo_darkroom_manager.core.domain.tidy_recipe import (
    TAKEN,
    WANTED_TWICE,
    TidyClash,
    TidyPlan,
    TidyRecipe,
)

BATCH = "Camera/2026/2026-10 Walk"


@pytest.fixture
def batch(tmp_path: Path) -> Path:
    folder = tmp_path / BATCH
    folder.mkdir(parents=True)
    return folder


def _files(folder: Path, *names: str) -> None:
    for name in names:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(name.encode())


def _plan(tmp_path: Path, path: str = BATCH) -> TidyPlan:
    return TidyRecipe(Darkroom(tmp_path)).plan(darkroom_path(path))


def test_a_photo_and_its_sidecar_go_to_photos(tmp_path: Path, batch: Path) -> None:
    _files(batch, "shot.jpg", "shot.xmp", "notes.txt")
    plan = _plan(tmp_path)
    assert set(plan.photos) == {
        Move(batch / "shot.jpg", batch / "PHOTOS" / "shot.jpg"),
        Move(batch / "shot.xmp", batch / "PHOTOS" / "shot.xmp"),
    }
    assert plan.videos == plan.clashes == plan.left_alone == ()


def test_a_video_and_its_sidecar_go_to_videos(tmp_path: Path, batch: Path) -> None:
    _files(batch, "clip.mov", "clip.xmp", "PHOTOS/b.mp4", "PHOTOS/b.xmp")
    targets = {m.source.name: m.target for m in _plan(tmp_path).videos}
    assert targets == {
        "clip.mov": batch / "VIDEOS" / "clip.mov",
        "clip.xmp": batch / "VIDEOS" / "clip.xmp",
        "b.mp4": batch / "VIDEOS" / "b.mp4",
        "b.xmp": batch / "VIDEOS" / "b.xmp",
    }


def test_a_photo_in_videos_goes_to_the_sibling_photos(
    tmp_path: Path, batch: Path
) -> None:
    _files(batch, "iPhone/VIDEOS/shot.jpg")
    (move,) = _plan(tmp_path).photos
    assert move.target == batch / "iPhone" / "PHOTOS" / "shot.jpg"


def test_files_in_their_bucket_stay(tmp_path: Path, batch: Path) -> None:
    _files(batch, "PHOTOS/ok.jpg", "VIDEOS/ok.mp4")
    assert _plan(tmp_path) == TidyPlan(darkroom_path(BATCH))


def test_every_subfolder_gets_its_own_buckets(tmp_path: Path, batch: Path) -> None:
    _files(batch, "nested/deep/a.jpg")
    (move,) = _plan(tmp_path).photos
    assert move.target == batch / "nested" / "deep" / "PHOTOS" / "a.jpg"


def test_publish_is_never_tidied(tmp_path: Path, batch: Path) -> None:
    _files(batch, "PUBLISH/ignore.jpg", "keep.jpg")
    assert [m.source.name for m in _plan(tmp_path).photos] == ["keep.jpg"]
    assert _plan(tmp_path, f"{BATCH}/PUBLISH") == TidyPlan(
        darkroom_path(f"{BATCH}/PUBLISH")
    )


def test_a_multi_dot_name_is_grouped_by_its_first_part(
    tmp_path: Path, batch: Path
) -> None:
    _files(batch, "IMG.0001.jpg", "IMG.0001.xmp")
    assert _plan(tmp_path).photos == ()


def test_a_photo_and_a_video_sharing_a_name_are_left_alone(
    tmp_path: Path, batch: Path
) -> None:
    _files(batch, "live.heic", "live.mov")
    plan = _plan(tmp_path)
    assert plan.photos == plan.videos == ()
    assert [(a.file.name, a.reason) for a in plan.left_alone] == [
        ("live.heic", "a photo and a video share its name"),
        ("live.mov", "a photo and a video share its name"),
    ]


def test_a_taken_target_is_a_clash_naming_the_file_there(
    tmp_path: Path, batch: Path
) -> None:
    _files(batch, "a.jpg", "b.jpg", "PHOTOS/A.JPG")
    plan = _plan(tmp_path)
    assert [m.source.name for m in plan.photos] == ["b.jpg"]
    assert plan.clashes == (
        TidyClash(
            darkroom_path(f"{BATCH}/a.jpg"),
            darkroom_path(f"{BATCH}/PHOTOS/a.jpg"),
            darkroom_path(f"{BATCH}/PHOTOS/A.JPG"),
            TAKEN,
        ),
    )


def test_two_files_for_one_target_clash(tmp_path: Path, batch: Path) -> None:
    _files(batch, "a.jpg", "VIDEOS/a.jpg")
    plan = _plan(tmp_path)
    assert len(plan.photos) == 1
    ((clash),) = plan.clashes
    assert clash.reason == WANTED_TWICE
    assert clash.file == darkroom_path(f"{BATCH}/VIDEOS/a.jpg")
    assert clash.taken_by == darkroom_path(f"{BATCH}/a.jpg")


def test_planning_changes_nothing_and_repeats(tmp_path: Path, batch: Path) -> None:
    _files(batch, "a.jpg", "b.mp4", "sub/c.jpg")
    before = sorted(tmp_path.rglob("*"))
    assert _plan(tmp_path) == _plan(tmp_path)
    assert sorted(tmp_path.rglob("*")) == before


def test_every_file_that_waits_is_counted(tmp_path: Path, batch: Path) -> None:
    _files(batch, "shot.jpg", "shot.xmp", "clip.mov", "notes.txt")
    _files(batch, "taken.jpg", "PHOTOS/taken.jpg", "live.heic", "live.mov")
    recipe = TidyRecipe(Darkroom(tmp_path))
    assert recipe.untidy_files_in(darkroom_path(BATCH)) == 4
    assert recipe.untidy_files_in(darkroom_path(f"{BATCH}/PHOTOS")) == 0


def test_untidy_looks_at_the_folder_itself_only(tmp_path: Path, batch: Path) -> None:
    _files(batch, "sub/a.jpg", "PUBLISH/b.jpg", "x/live.jpg", "x/live.mov")
    recipe = TidyRecipe(Darkroom(tmp_path))
    assert recipe.untidy_files_in(darkroom_path(BATCH)) == 0
    assert recipe.untidy_files_in(darkroom_path(f"{BATCH}/sub")) == 1
    assert recipe.untidy_files_in(darkroom_path(f"{BATCH}/PUBLISH")) == 0
    assert recipe.untidy_files_in(darkroom_path(f"{BATCH}/x")) == 0
    assert recipe.untidy_files_in(darkroom_path(f"{BATCH}/missing")) == 0


@pytest.mark.parametrize("path", [BATCH, f"{BATCH}/publish"])
def test_publish_is_never_tidied_in_any_letter_case(
    tmp_path: Path, batch: Path, path: str
) -> None:
    _files(batch, "publish/edit.jpg")
    assert _plan(tmp_path, path) == TidyPlan(darkroom_path(path))
    recipe = TidyRecipe(Darkroom(tmp_path))
    assert recipe.untidy_files_in(darkroom_path(f"{BATCH}/publish")) == 0


def test_buckets_are_known_in_any_letter_case(tmp_path: Path, batch: Path) -> None:
    _files(batch, "a.jpg", "photos/b.jpg", "photos/c.mp4", "Videos/d.mp4")
    plan = _plan(tmp_path)
    # Compared as text: Windows paths are equal in any letter case.
    assert [str(m.target) for m in plan.photos] == [str(batch / "photos" / "a.jpg")]
    assert [str(m.target) for m in plan.videos] == [str(batch / "Videos" / "c.mp4")]
