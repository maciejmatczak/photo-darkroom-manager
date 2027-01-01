"""Tests for the tidy recipe: what is untidy, and where each file goes."""

from pathlib import Path

import pytest

from photo_darkroom_manager.core.domain import tidy_recipe
from photo_darkroom_manager.core.domain.darkroom import Darkroom
from photo_darkroom_manager.core.domain.darkroom_path import darkroom_path
from photo_darkroom_manager.core.domain.media import MediaKind
from photo_darkroom_manager.core.domain.move import Move
from photo_darkroom_manager.core.domain.tidy_recipe import (
    TAKEN,
    WANTED_TWICE,
    TakenTarget,
    TidyClash,
    TidyPlan,
    TidyRecipe,
)

CAMERA = "2026/2026-10 Walk/Camera"


@pytest.fixture
def camera(tmp_path: Path) -> Path:
    folder = tmp_path / CAMERA
    folder.mkdir(parents=True)
    return folder


def _files(folder: Path, *names: str) -> None:
    for name in names:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(name.encode())


def _plan(tmp_path: Path, path: str = CAMERA) -> TidyPlan:
    return TidyRecipe(Darkroom(tmp_path)).plan(darkroom_path(path))


def _all(things: tuple[tuple[Move, ...], ...]) -> list[Move]:
    return [move for thing in things for move in thing]


def _targets(things: tuple[tuple[Move, ...], ...], camera: Path) -> dict[str, str]:
    return {
        m.source.relative_to(camera).as_posix(): m.target.relative_to(camera).as_posix()
        for m in _all(things)
    }


def test_a_photo_and_its_sidecar_go_to_photos(tmp_path: Path, camera: Path) -> None:
    _files(camera, "shot.jpg", "shot.xmp", "notes.txt")
    plan = _plan(tmp_path)
    sidecar = camera / "shot.xmp"
    assert plan.photos == (
        (
            Move(sidecar, camera / "PHOTOS" / "shot.xmp"),
            Move(camera / "shot.jpg", camera / "PHOTOS" / "shot.jpg", needs=(sidecar,)),
        ),
    )
    assert plan.videos == plan.clashes == plan.left_alone == ()


@pytest.mark.parametrize(
    "names",
    [
        ("a.raf",),
        ("a.raf", "a.jpg"),
        ("a.raf", "a.xmp", "a.raf.dop"),
        ("a.jpg", "a.heic"),
        ("A.RAF", "a.xmp"),
        ("2026.10.12 Walk.jpg", "2026.10.12 Walk.xmp"),
    ],
)
def test_one_photo_of_several_files_moves_whole(
    tmp_path: Path, camera: Path, names: tuple[str, ...]
) -> None:
    _files(camera, *names)
    (moves,) = _plan(tmp_path).photos
    assert {m.source.name for m in moves} == set(names)
    assert {m.target.parent for m in moves} == {camera / "PHOTOS"}


def test_a_raw_file_joins_its_jpeg_in_photos(tmp_path: Path, camera: Path) -> None:
    _files(camera, "a.raf", "PHOTOS/a.jpg")
    plan = _plan(tmp_path)
    assert _targets(plan.photos, camera) == {"a.raf": "PHOTOS/a.raf"}
    assert plan.clashes == ()


def test_a_sidecar_whose_photo_is_in_another_folder_stays(
    tmp_path: Path, camera: Path
) -> None:
    _files(camera, "a.xmp", "PHOTOS/a.jpg", "sub/b.jpg", "b.xmp")
    plan = _plan(tmp_path)
    assert _targets(plan.photos, camera) == {"sub/b.jpg": "sub/PHOTOS/b.jpg"}
    assert plan.videos == plan.clashes == ()


def test_photos_with_longer_names_keep_their_own_sidecars(
    tmp_path: Path, camera: Path
) -> None:
    _files(camera, "IMG_1.jpg", "IMG_1.edit.jpg", "IMG_1.xmp", "IMG_1.edit.xmp")
    names = [[m.source.name for m in moves] for moves in _plan(tmp_path).photos]
    assert names == [
        ["IMG_1.edit.xmp", "IMG_1.edit.jpg"],
        ["IMG_1.xmp", "IMG_1.jpg"],
    ]


def test_a_video_and_its_sidecar_go_to_videos(tmp_path: Path, camera: Path) -> None:
    _files(camera, "clip.mov", "clip.xmp", "PHOTOS/b.mp4", "PHOTOS/b.xmp")
    assert _targets(_plan(tmp_path).videos, camera) == {
        "clip.mov": "VIDEOS/clip.mov",
        "clip.xmp": "VIDEOS/clip.xmp",
        "PHOTOS/b.mp4": "VIDEOS/b.mp4",
        "PHOTOS/b.xmp": "VIDEOS/b.xmp",
    }


def test_a_photo_in_videos_goes_to_the_sibling_photos(
    tmp_path: Path, camera: Path
) -> None:
    _files(camera, "iPhone/VIDEOS/shot.jpg")
    ((move,),) = _plan(tmp_path).photos
    assert move.target == camera / "iPhone" / "PHOTOS" / "shot.jpg"


def test_files_in_their_bucket_stay(tmp_path: Path, camera: Path) -> None:
    _files(camera, "PHOTOS/ok.jpg", "VIDEOS/ok.mp4")
    assert _plan(tmp_path) == TidyPlan(darkroom_path(CAMERA))


def test_every_subfolder_gets_its_own_buckets(tmp_path: Path, camera: Path) -> None:
    _files(camera, "nested/deep/a.jpg")
    ((move,),) = _plan(tmp_path).photos
    assert move.target == camera / "nested" / "deep" / "PHOTOS" / "a.jpg"


def test_publish_is_never_tidied(tmp_path: Path, camera: Path) -> None:
    _files(camera, "PUBLISH/ignore.jpg", "keep.jpg")
    assert [m.source.name for m in _all(_plan(tmp_path).photos)] == ["keep.jpg"]
    assert _plan(tmp_path, f"{CAMERA}/PUBLISH") == TidyPlan(
        darkroom_path(f"{CAMERA}/PUBLISH")
    )


def test_a_photo_and_a_video_sharing_a_name_go_their_own_ways(
    tmp_path: Path, camera: Path
) -> None:
    _files(camera, "live.heic", "live.mov", "live.xmp", "live.mov.xmp", "live.heic.xmp")
    plan = _plan(tmp_path)
    assert _targets(plan.photos, camera) == {
        "live.xmp": "PHOTOS/live.xmp",
        "live.heic.xmp": "PHOTOS/live.heic.xmp",
        "live.heic": "PHOTOS/live.heic",
    }
    assert _targets(plan.videos, camera) == {
        "live.mov.xmp": "VIDEOS/live.mov.xmp",
        "live.mov": "VIDEOS/live.mov",
    }
    assert plan.left_alone == plan.clashes == ()


def _id(name: str):
    return darkroom_path(f"{CAMERA}/{name}")


def test_a_taken_target_keeps_the_whole_photo(tmp_path: Path, camera: Path) -> None:
    _files(camera, "a.jpg", "a.raf", "a.xmp", "b.jpg", "PHOTOS/A.JPG")
    plan = _plan(tmp_path)
    assert [m.source.name for m in _all(plan.photos)] == ["b.jpg"]
    assert plan.clashes == (
        TidyClash(
            MediaKind.PHOTO,
            (_id("a.xmp"), _id("a.jpg"), _id("a.raf")),
            (
                TakenTarget(
                    _id("a.jpg"), _id("PHOTOS/a.jpg"), _id("PHOTOS/A.JPG"), TAKEN
                ),
            ),
        ),
    )


def test_a_taken_sidecar_target_keeps_the_whole_video(
    tmp_path: Path, camera: Path
) -> None:
    _files(camera, "a.mp4", "a.xmp", "VIDEOS/a.xmp")
    plan = _plan(tmp_path)
    assert plan.videos == ()
    (clash,) = plan.clashes
    assert (clash.kind, clash.files) == (MediaKind.VIDEO, (_id("a.xmp"), _id("a.mp4")))
    assert [t.file for t in clash.taken] == [_id("a.xmp")]


def test_two_files_for_one_target_clash_as_whole_photos(
    tmp_path: Path, camera: Path
) -> None:
    _files(camera, "a.jpg", "VIDEOS/a.jpg", "VIDEOS/a.raf")
    plan = _plan(tmp_path)
    assert [m.source for m in _all(plan.photos)] == [camera / "a.jpg"]
    (clash,) = plan.clashes
    assert clash.files == (_id("VIDEOS/a.jpg"), _id("VIDEOS/a.raf"))
    (taken,) = clash.taken
    assert (taken.file, taken.taken_by, taken.reason) == (
        _id("VIDEOS/a.jpg"),
        _id("a.jpg"),
        WANTED_TWICE,
    )


def test_a_photo_that_clashes_claims_no_target(tmp_path: Path, camera: Path) -> None:
    _files(camera, "a.jpg", "a.xmp", "PHOTOS/a.xmp", "VIDEOS/a.jpg")
    plan = _plan(tmp_path)
    assert [m.source for m in _all(plan.photos)] == [camera / "VIDEOS" / "a.jpg"]
    assert [c.files for c in plan.clashes] == [(_id("a.xmp"), _id("a.jpg"))]


def test_planning_changes_nothing_and_repeats(tmp_path: Path, camera: Path) -> None:
    _files(camera, "a.jpg", "b.mp4", "sub/c.jpg")
    before = sorted(tmp_path.rglob("*"))
    assert _plan(tmp_path) == _plan(tmp_path)
    assert sorted(tmp_path.rglob("*")) == before


def test_every_photo_and_video_that_waits_is_counted(
    tmp_path: Path, camera: Path
) -> None:
    _files(camera, "shot.jpg", "shot.raf", "shot.xmp", "clip.mov", "notes.txt")
    _files(camera, "taken.jpg", "PHOTOS/taken.jpg", "live.heic", "live.mov")
    recipe = TidyRecipe(Darkroom(tmp_path))
    assert recipe.untidy_media_in(darkroom_path(CAMERA)) == 5
    assert recipe.untidy_media_in(darkroom_path(f"{CAMERA}/PHOTOS")) == 0


def test_untidy_looks_at_the_folder_itself_only(tmp_path: Path, camera: Path) -> None:
    _files(camera, "sub/a.jpg", "PUBLISH/b.jpg", "x/only.xmp")
    recipe = TidyRecipe(Darkroom(tmp_path))
    assert recipe.untidy_media_in(darkroom_path(CAMERA)) == 0
    assert recipe.untidy_media_in(darkroom_path(f"{CAMERA}/sub")) == 1
    assert recipe.untidy_media_in(darkroom_path(f"{CAMERA}/PUBLISH")) == 0
    assert recipe.untidy_media_in(darkroom_path(f"{CAMERA}/x")) == 0
    assert recipe.untidy_media_in(darkroom_path(f"{CAMERA}/missing")) == 0


@pytest.mark.parametrize("path", [CAMERA, f"{CAMERA}/publish"])
def test_publish_is_never_tidied_in_any_letter_case(
    tmp_path: Path, camera: Path, path: str
) -> None:
    _files(camera, "publish/edit.jpg")
    assert _plan(tmp_path, path) == TidyPlan(darkroom_path(path))
    recipe = TidyRecipe(Darkroom(tmp_path))
    assert recipe.untidy_media_in(darkroom_path(f"{CAMERA}/publish")) == 0


def test_buckets_are_known_in_any_letter_case(tmp_path: Path, camera: Path) -> None:
    _files(camera, "a.jpg", "photos/b.jpg", "photos/c.mp4", "Videos/d.mp4")
    plan = _plan(tmp_path)
    # Compared as text: Windows paths are equal in any letter case.
    assert [str(m.target) for m in _all(plan.photos)] == [
        str(camera / "photos" / "a.jpg")
    ]
    assert [str(m.target) for m in _all(plan.videos)] == [
        str(camera / "Videos" / "c.mp4")
    ]


def test_target_folders_are_not_looked_up_for_every_photo(
    tmp_path: Path, camera: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Each look-up lists the folder: one per photo grows with the square.
    asked: list[str] = []
    real = tidy_recipe.own_folder_in

    def counted(parent: Path, own_name: str) -> Path:
        asked.append(own_name)
        return real(parent, own_name)

    monkeypatch.setattr(tidy_recipe, "own_folder_in", counted)
    _files(camera, *(f"shot{i}.jpg" for i in range(20)), "a.mov", "b.mov")
    recipe = TidyRecipe(Darkroom(tmp_path))

    assert recipe.untidy_media_in(darkroom_path(CAMERA)) == 22
    assert sorted(asked) == ["PHOTOS", "VIDEOS"]

    asked.clear()
    assert len(_plan(tmp_path).photos) == 20
    assert sorted(asked) == ["PHOTOS", "VIDEOS"]


def test_a_batch_tidies_each_device_and_reports_loose_files(tmp_path: Path) -> None:
    walk = tmp_path / "2026" / "2026-10 Walk"
    _files(walk, "Camera/a.jpg", "Phone/b.mp4", "loose.jpg", "loose.xmp")
    _files(walk, "PHOTOS/c.jpg")

    plan = _plan(tmp_path, "2026/2026-10 Walk")

    assert _targets(plan.photos, walk) == {"Camera/a.jpg": "Camera/PHOTOS/a.jpg"}
    assert _targets(plan.videos, walk) == {"Phone/b.mp4": "Phone/VIDEOS/b.mp4"}
    assert [(item.file.as_posix(), item.reason) for item in plan.left_alone] == [
        (
            "2026/2026-10 Walk",
            "2 files directly in the batch: move them into a device's folder",
        ),
        (
            "2026/2026-10 Walk/PHOTOS",
            "directly in the batch: it belongs in a device's folder",
        ),
    ]
