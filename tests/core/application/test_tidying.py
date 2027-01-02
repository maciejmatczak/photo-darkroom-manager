"""Tests for tidying: the preview, the run as agreed, and its report."""

from pathlib import Path

import pytest

from photo_darkroom_manager.core.application.tidying import Tidying
from photo_darkroom_manager.core.domain.changes import Tidy
from photo_darkroom_manager.core.domain.darkroom import Darkroom, NoSuchFolder
from photo_darkroom_manager.core.domain.darkroom_path import darkroom_path
from photo_darkroom_manager.core.domain.runs import (
    Failure,
    OnClash,
    Outcome,
    StoppedOnClashes,
)
from photo_darkroom_manager.core.domain.tidy_recipe import TAKEN, TidyRecipe

from .conftest import Areas, FakeRunLog, FakeTransfer, every_file, write

CAMERA = darkroom_path("2026/2026-10 Walk/Camera")


@pytest.fixture
def tidying(
    darkroom: Darkroom, transfer: FakeTransfer, fake_run_log: FakeRunLog
) -> Tidying:
    return Tidying(darkroom, TidyRecipe(darkroom), transfer, fake_run_log)


@pytest.fixture
def camera(areas: Areas) -> Path:
    folder = areas.darkroom / CAMERA
    folder.mkdir(parents=True)
    return folder


def _preview(tidying: Tidying, path=CAMERA):
    return tidying.plan(Tidy(path)).preview


def _run(tidying: Tidying, watch, path=CAMERA, choice=OnClash.STOP):
    return tidying.plan(Tidy(path)).do(choice, watch)


def test_the_preview_counts_photos_and_videos(tidying: Tidying, camera: Path) -> None:
    write(camera / "a.jpg")
    write(camera / "a.xmp")
    write(camera / "clip.mp4")
    preview = _preview(tidying)
    assert (preview.path, preview.photos, preview.videos) == (CAMERA, 1, 1)
    assert preview.files == 3
    assert preview.clashes == ()
    assert preview.needs_confirmation
    assert len(preview.fingerprint) == 12


def test_a_tidy_folder_needs_no_confirmation(tidying: Tidying, camera: Path) -> None:
    write(camera / "PHOTOS" / "a.jpg")
    preview = _preview(tidying)
    assert (preview.photos, preview.videos) == (0, 0)
    assert not preview.needs_confirmation


def test_preparing_changes_nothing(tidying: Tidying, camera: Path) -> None:
    write(camera / "a.jpg")
    _preview(tidying)
    assert (camera / "a.jpg").exists()
    assert not (camera / "PHOTOS").exists()


def test_the_run_moves_and_reports(
    tidying: Tidying, camera: Path, watch, fake_run_log: FakeRunLog
) -> None:
    write(camera / "a.jpg")
    write(camera / "clip.mp4")
    report = _run(tidying, watch)
    assert (camera / "PHOTOS" / "a.jpg").exists()
    assert (camera / "VIDEOS" / "clip.mp4").exists()
    assert (report.photos_moved, report.videos_moved) == (1, 1)
    assert (report.failed, report.skipped, report.not_reached) == ((), 0, 0)
    assert report.outcome is Outcome.DONE
    assert report.changed == (CAMERA,)
    assert report.log == fake_run_log.folder / "tidy.log"
    assert fake_run_log.started == [("tidy", CAMERA)]
    (started,) = fake_run_log.lines.events("tidy_started")
    assert started["choice"] == "STOP"


def test_a_video_s_sidecar_goes_with_it_to_videos(
    tidying: Tidying, camera: Path, watch
) -> None:
    write(camera / "clip.mp4")
    write(camera / "clip.xmp")
    write(camera / "PHOTOS" / "shot.mov")
    write(camera / "PHOTOS" / "shot.xmp")
    report = _run(tidying, watch)
    assert sorted(p.name for p in (camera / "VIDEOS").iterdir()) == [
        "clip.mp4",
        "clip.xmp",
        "shot.mov",
        "shot.xmp",
    ]
    assert not (camera / "PHOTOS" / "PHOTOS").exists()
    assert (report.videos_moved, report.files_moved) == (2, 4)


def test_a_changed_folder_makes_another_plan(tidying: Tidying, camera: Path) -> None:
    write(camera / "a.jpg")
    agreed = _preview(tidying).fingerprint
    assert _preview(tidying).fingerprint == agreed
    write(camera / "late.jpg")
    assert _preview(tidying).fingerprint != agreed


def _with_a_clash(camera: Path) -> None:
    write(camera / "a.jpg", "loose")
    write(camera / "b.jpg")
    write(camera / "PHOTOS" / "a.jpg", "other")


def test_clashes_are_shown_with_both_sides(tidying: Tidying, camera: Path) -> None:
    _with_a_clash(camera)
    preview = _preview(tidying)
    (clash,) = preview.clashes
    assert clash.files == (CAMERA / "a.jpg",)
    (taken,) = clash.taken
    assert taken.file == CAMERA / "a.jpg"
    assert taken.taken_by == CAMERA / "PHOTOS" / "a.jpg"
    assert taken.reason == TAKEN
    assert preview.photos == 1


def test_stop_on_clashes_is_refused_and_changes_nothing(
    tidying: Tidying,
    areas: Areas,
    camera: Path,
    watch,
    transfer: FakeTransfer,
    fake_run_log: FakeRunLog,
) -> None:
    _with_a_clash(camera)
    before = every_file(areas)
    with pytest.raises(StoppedOnClashes):
        _run(tidying, watch, choice=OnClash.STOP)
    assert transfer.runs == []
    assert fake_run_log.started == []
    assert every_file(areas) == before


def test_skip_moves_the_rest(
    tidying: Tidying, camera: Path, watch, fake_run_log: FakeRunLog
) -> None:
    _with_a_clash(camera)
    report = _run(tidying, watch, choice=OnClash.SKIP)
    assert (camera / "PHOTOS" / "b.jpg").exists()
    assert (camera / "a.jpg").read_text(encoding="utf-8") == "loose"
    assert (report.photos_moved, report.skipped) == (1, 1)
    assert report.outcome is Outcome.DONE
    (skipped,) = fake_run_log.lines.events("step_skipped")
    assert skipped["source"] == str(camera / "a.jpg")


def test_failures_are_named_in_the_darkroom(
    tidying: Tidying, camera: Path, watch, transfer: FakeTransfer
) -> None:
    write(camera / "a.jpg")
    write(camera / "b.jpg")
    transfer.fail["b.jpg"] = "disk full"
    report = _run(tidying, watch)
    assert report.failed == (Failure(CAMERA / "b.jpg", "disk full"),)
    assert report.outcome is Outcome.FAILED
    assert report.photos_moved == 1


def test_a_stopped_run_says_so_and_counts_add_up(
    tidying: Tidying, camera: Path, watch
) -> None:
    for name in ("a.jpg", "b.jpg", "c.jpg"):
        write(camera / name)
    watch.cancel_after = 1
    report = _run(tidying, watch)
    assert report.outcome is Outcome.STOPPED
    assert (report.photos_moved, report.not_reached) == (1, 2)


def test_nothing_to_tidy_runs_nothing(
    tidying: Tidying, camera: Path, watch, fake_run_log: FakeRunLog
) -> None:
    report = _run(tidying, watch)
    assert fake_run_log.started == []
    assert (report.photos_moved, report.videos_moved, report.log) == (0, 0, None)


def test_what_was_left_alone_is_in_the_preview_and_the_report(
    tidying: Tidying, camera: Path, watch, monkeypatch: pytest.MonkeyPatch
) -> None:
    write(camera / "locked" / "a.jpg")
    listing = Path.iterdir

    def iterdir(folder: Path):
        if folder.name == "locked":
            raise PermissionError(13, "Access is denied")
        return listing(folder)

    monkeypatch.setattr(Path, "iterdir", iterdir)
    preview = _preview(tidying)
    assert [a.file.name for a in preview.left_alone] == ["locked"]
    report = _run(tidying, watch)
    assert report.left_alone == preview.left_alone


def test_a_missing_folder_is_refused_naming_it(tidying: Tidying, camera: Path) -> None:
    gone = darkroom_path("2026/2026-10 Gone/Camera")
    with pytest.raises(NoSuchFolder, match="2026-10 Gone"):
        _preview(tidying, gone)


def test_a_file_is_not_a_folder_to_tidy(tidying: Tidying, camera: Path) -> None:
    write(camera / "a.jpg")
    with pytest.raises(NoSuchFolder):
        _preview(tidying, CAMERA / "a.jpg")


def test_a_folder_typed_in_another_case_is_tidied_as_spelled_on_disk(
    tidying: Tidying, camera: Path, watch
) -> None:
    write(camera / "a.jpg")
    typed = darkroom_path("2026/2026-10 walk/camera")
    assert _preview(tidying, typed).path.as_posix() == CAMERA.as_posix()
    report = _run(tidying, watch, typed)
    assert report.path.as_posix() == CAMERA.as_posix()
    assert [p.as_posix() for p in report.changed] == [CAMERA.as_posix()]


def test_publish_typed_in_another_case_is_still_not_tidied(
    tidying: Tidying, camera: Path
) -> None:
    write(camera / "PUBLISH" / "a.jpg")
    typed = darkroom_path("2026/2026-10 Walk/Camera/publish")
    assert _preview(tidying, typed).photos == 0


def _photo_and_its_files(camera: Path) -> None:
    for name in ("a.raf", "a.jpg", "a.xmp", "a.raf.dop", "b.jpg"):
        write(camera / name, name)


def test_a_photo_counts_once_and_its_files_are_counted(
    tidying: Tidying, camera: Path, watch
) -> None:
    _photo_and_its_files(camera)
    preview = _preview(tidying)
    assert (preview.photos, preview.videos, preview.files) == (2, 0, 5)
    report = _run(tidying, watch)
    assert (report.photos_moved, report.files_moved) == (2, 5)


def test_a_clashing_photo_is_skipped_whole(
    tidying: Tidying, camera: Path, watch, fake_run_log: FakeRunLog
) -> None:
    _photo_and_its_files(camera)
    write(camera / "PHOTOS" / "a.raf.dop", "older")
    report = _run(tidying, watch, choice=OnClash.SKIP)
    assert (report.photos_moved, report.files_moved, report.skipped) == (1, 1, 1)
    assert {p.name for p in camera.iterdir() if p.is_file()} == {
        "a.raf",
        "a.jpg",
        "a.xmp",
        "a.raf.dop",
    }
    skipped = fake_run_log.lines.events("step_skipped")
    assert {Path(s["source"]).name: s["reason"] for s in skipped} == {
        "a.xmp": "kept with its photo",
        "a.raf.dop": TAKEN,
        "a.jpg": "kept with its photo",
        "a.raf": "kept with its photo",
    }


def test_stop_on_clashes_reaches_no_file_of_any_photo(
    tidying: Tidying, areas: Areas, camera: Path, watch
) -> None:
    _photo_and_its_files(camera)
    write(camera / "PHOTOS" / "a.raf.dop", "older")
    before = every_file(areas)
    with pytest.raises(StoppedOnClashes):
        _run(tidying, watch, choice=OnClash.STOP)
    assert every_file(areas) == before


def test_a_photo_stopped_halfway_is_not_counted_as_moved(
    tidying: Tidying, camera: Path, watch
) -> None:
    _photo_and_its_files(camera)
    watch.cancel_after = 3
    report = _run(tidying, watch)
    assert (report.photos_moved, report.files_moved, report.not_reached) == (0, 3, 2)


def test_files_that_go_beside_the_tidied_folder_change_the_one_above(
    tidying: Tidying, camera: Path, watch
) -> None:
    """A video in PHOTOS goes to the VIDEOS next to it, outside PHOTOS."""
    write(camera / "PHOTOS" / "clip.mp4")

    report = _run(tidying, watch, CAMERA / "PHOTOS")

    assert (camera / "VIDEOS" / "clip.mp4").exists()
    assert report.changed == (CAMERA,)


def test_a_stopped_run_with_failures_counts_as_stopped(
    tidying: Tidying, camera: Path, watch, transfer: FakeTransfer
) -> None:
    for name in ("a.jpg", "b.jpg", "c.jpg"):
        write(camera / name)
    transfer.fail["a.jpg"] = "disk full"
    watch.cancel_after = 1
    report = _run(tidying, watch)
    assert report.outcome is Outcome.STOPPED
    assert len(report.failed) == 1


def test_nothing_goes_into_a_folder_that_cannot_be_listed(
    tidying: Tidying, camera: Path, unlistable: set[Path], watch
) -> None:
    write(camera / "PHOTOS" / "a.jpg")
    write(camera / "a.jpg")
    write(camera / "b.jpg")
    write(camera / "v.mp4")
    unlistable.add(camera / "PHOTOS")

    preview = _preview(tidying)

    assert (preview.photos, preview.videos) == (0, 1)
    assert [left.file for left in preview.left_alone] == [CAMERA / "PHOTOS"]
    assert preview.left_alone[0].reason.startswith("cannot be read")
    _run(tidying, watch)
    assert (camera / "a.jpg").exists()
    assert (camera / "b.jpg").exists()
    assert (camera / "VIDEOS" / "v.mp4").exists()


def test_a_device_folder_that_cannot_be_listed_is_told(
    tidying: Tidying, camera: Path, unlistable: set[Path]
) -> None:
    write(camera / "a.jpg")
    unlistable.add(camera)

    for path in (CAMERA, CAMERA.parent):
        preview = _preview(tidying, path)
        assert preview.files == 0
        assert [left.file for left in preview.left_alone] == [CAMERA]
