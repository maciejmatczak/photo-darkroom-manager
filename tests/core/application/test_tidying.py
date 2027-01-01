"""Tests for tidying: the preview, the run as agreed, and its report."""

from pathlib import Path

import pytest

from photo_darkroom_manager.core.application.tidying import Tidying
from photo_darkroom_manager.core.domain.darkroom import Darkroom, NoSuchFolder
from photo_darkroom_manager.core.domain.darkroom_path import darkroom_path
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint
from photo_darkroom_manager.core.domain.runs import (
    STOPPED_BY_USER,
    STOPPED_ON_CLASHES,
    Failure,
    PlanChanged,
    RunInProgress,
    StopOrSkip,
)
from photo_darkroom_manager.core.domain.tidy_recipe import TAKEN, TidyRecipe
from photo_darkroom_manager.core.filesystem.run_lock import RunLock

from .conftest import Areas, FakeRunLog, FakeTransfer, write

BATCH = darkroom_path("Camera/2026/2026-10 Walk")


@pytest.fixture
def tidying(
    darkroom: Darkroom,
    transfer: FakeTransfer,
    fake_run_log: FakeRunLog,
    run_lock: RunLock,
) -> Tidying:
    return Tidying(darkroom, TidyRecipe(darkroom), transfer, fake_run_log, run_lock)


@pytest.fixture
def batch(areas: Areas) -> Path:
    folder = areas.darkroom / BATCH
    folder.mkdir(parents=True)
    return folder


def _agree_and_run(tidying: Tidying, watch, path=BATCH, choice=StopOrSkip.STOP):
    preview = tidying.prepare(path)
    return tidying.run(path, preview.fingerprint, choice, watch)


def test_the_preview_counts_photos_and_videos(tidying: Tidying, batch: Path) -> None:
    write(batch / "a.jpg")
    write(batch / "a.xmp")
    write(batch / "clip.mp4")
    preview = tidying.prepare(BATCH)
    assert (preview.path, preview.photos, preview.videos) == (BATCH, 1, 1)
    assert preview.files == 3
    assert preview.clashes == ()
    assert preview.needs_confirmation
    assert len(preview.fingerprint) == 12


def test_a_tidy_folder_needs_no_confirmation(tidying: Tidying, batch: Path) -> None:
    write(batch / "PHOTOS" / "a.jpg")
    preview = tidying.prepare(BATCH)
    assert (preview.photos, preview.videos) == (0, 0)
    assert not preview.needs_confirmation


def test_preparing_changes_nothing(tidying: Tidying, batch: Path) -> None:
    write(batch / "a.jpg")
    tidying.prepare(BATCH)
    assert (batch / "a.jpg").exists()
    assert not (batch / "PHOTOS").exists()


def test_the_run_moves_and_reports(
    tidying: Tidying, batch: Path, watch, fake_run_log: FakeRunLog
) -> None:
    write(batch / "a.jpg")
    write(batch / "clip.mp4")
    report = _agree_and_run(tidying, watch)
    assert (batch / "PHOTOS" / "a.jpg").exists()
    assert (batch / "VIDEOS" / "clip.mp4").exists()
    assert (report.photos_moved, report.videos_moved) == (1, 1)
    assert (report.failed, report.skipped, report.not_reached) == ((), 0, 0)
    assert report.stopped is None
    assert report.changed == (BATCH,)
    assert report.log == fake_run_log.folder / "tidy.log"
    assert fake_run_log.started == [("tidy", BATCH)]
    (started,) = fake_run_log.lines.events("tidy_started")
    assert started["choice"] == "STOP"


def test_a_video_s_sidecar_goes_with_it_to_videos(
    tidying: Tidying, batch: Path, watch
) -> None:
    write(batch / "clip.mp4")
    write(batch / "clip.xmp")
    write(batch / "PHOTOS" / "shot.mov")
    write(batch / "PHOTOS" / "shot.xmp")
    report = _agree_and_run(tidying, watch)
    assert sorted(p.name for p in (batch / "VIDEOS").iterdir()) == [
        "clip.mp4",
        "clip.xmp",
        "shot.mov",
        "shot.xmp",
    ]
    assert not (batch / "PHOTOS" / "PHOTOS").exists()
    assert (report.videos_moved, report.files_moved) == (2, 4)


def test_a_changed_folder_is_refused_before_anything_moves(
    tidying: Tidying, batch: Path, watch, transfer: FakeTransfer
) -> None:
    write(batch / "a.jpg")
    preview = tidying.prepare(BATCH)
    write(batch / "late.jpg")
    with pytest.raises(PlanChanged):
        tidying.run(BATCH, preview.fingerprint, StopOrSkip.STOP, watch)
    assert transfer.runs == []
    assert (batch / "a.jpg").exists()


def test_a_made_up_fingerprint_is_refused(tidying: Tidying, batch: Path, watch) -> None:
    write(batch / "a.jpg")
    with pytest.raises(PlanChanged):
        tidying.run(BATCH, Fingerprint("000000000000"), StopOrSkip.SKIP, watch)


def _with_a_clash(batch: Path) -> None:
    write(batch / "a.jpg", "loose")
    write(batch / "b.jpg")
    write(batch / "PHOTOS" / "a.jpg", "other")


def test_clashes_are_shown_with_both_sides(tidying: Tidying, batch: Path) -> None:
    _with_a_clash(batch)
    preview = tidying.prepare(BATCH)
    (clash,) = preview.clashes
    assert clash.files == (BATCH / "a.jpg",)
    (taken,) = clash.taken
    assert taken.file == BATCH / "a.jpg"
    assert taken.taken_by == BATCH / "PHOTOS" / "a.jpg"
    assert taken.reason == TAKEN
    assert preview.photos == 1


def test_stop_on_clashes_moves_nothing_and_opens_no_log(
    tidying: Tidying,
    batch: Path,
    watch,
    transfer: FakeTransfer,
    fake_run_log: FakeRunLog,
) -> None:
    _with_a_clash(batch)
    report = _agree_and_run(tidying, watch, choice=StopOrSkip.STOP)
    assert transfer.runs == []
    assert fake_run_log.started == []
    assert report.stopped == STOPPED_ON_CLASHES
    assert report.not_reached == 2
    assert report.log is None
    assert (batch / "b.jpg").exists()


def test_skip_moves_the_rest(
    tidying: Tidying, batch: Path, watch, fake_run_log: FakeRunLog
) -> None:
    _with_a_clash(batch)
    report = _agree_and_run(tidying, watch, choice=StopOrSkip.SKIP)
    assert (batch / "PHOTOS" / "b.jpg").exists()
    assert (batch / "a.jpg").read_text(encoding="utf-8") == "loose"
    assert (report.photos_moved, report.skipped, report.stopped) == (1, 1, None)
    (skipped,) = fake_run_log.lines.events("step_skipped")
    assert skipped["source"] == str(batch / "a.jpg")


def test_failures_are_named_in_the_darkroom(
    tidying: Tidying, batch: Path, watch, transfer: FakeTransfer
) -> None:
    write(batch / "a.jpg")
    write(batch / "b.jpg")
    transfer.fail["b.jpg"] = "disk full"
    report = _agree_and_run(tidying, watch)
    assert report.failed == (Failure(BATCH / "b.jpg", "disk full"),)
    assert report.photos_moved == 1


def test_a_stopped_run_says_so_and_counts_add_up(
    tidying: Tidying, batch: Path, watch
) -> None:
    for name in ("a.jpg", "b.jpg", "c.jpg"):
        write(batch / name)
    watch.cancel_after = 1
    report = _agree_and_run(tidying, watch)
    assert report.stopped == STOPPED_BY_USER
    assert (report.photos_moved, report.not_reached) == (1, 2)


def test_nothing_to_tidy_runs_nothing(
    tidying: Tidying, batch: Path, watch, fake_run_log: FakeRunLog
) -> None:
    report = _agree_and_run(tidying, watch)
    assert fake_run_log.started == []
    assert (report.photos_moved, report.videos_moved, report.log) == (0, 0, None)


def test_a_second_run_at_once_is_refused(
    tidying: Tidying, batch: Path, watch, run_lock: RunLock
) -> None:
    write(batch / "a.jpg")
    preview = tidying.prepare(BATCH)
    with run_lock.held("archive"), pytest.raises(RunInProgress, match="archive"):
        tidying.run(BATCH, preview.fingerprint, StopOrSkip.STOP, watch)
    assert (batch / "a.jpg").exists()


def test_what_was_left_alone_is_in_the_preview_and_the_report(
    tidying: Tidying, batch: Path, watch, monkeypatch: pytest.MonkeyPatch
) -> None:
    write(batch / "locked" / "a.jpg")
    listing = Path.iterdir

    def iterdir(folder: Path):
        if folder.name == "locked":
            raise PermissionError(13, "Access is denied")
        return listing(folder)

    monkeypatch.setattr(Path, "iterdir", iterdir)
    preview = tidying.prepare(BATCH)
    assert [a.file.name for a in preview.left_alone] == ["locked"]
    report = tidying.run(BATCH, preview.fingerprint, StopOrSkip.STOP, watch)
    assert report.left_alone == preview.left_alone


def test_a_missing_folder_is_refused_naming_it(tidying: Tidying, batch: Path) -> None:
    gone = darkroom_path("Camera/2026/2026-10 Gone")
    with pytest.raises(NoSuchFolder, match="2026-10 Gone"):
        tidying.prepare(gone)


def test_a_file_is_not_a_folder_to_tidy(tidying: Tidying, batch: Path) -> None:
    write(batch / "a.jpg")
    with pytest.raises(NoSuchFolder):
        tidying.prepare(BATCH / "a.jpg")


def test_a_folder_typed_in_another_case_is_tidied_as_spelled_on_disk(
    tidying: Tidying, batch: Path, watch
) -> None:
    write(batch / "a.jpg")
    typed = darkroom_path("camera/2026/2026-10 walk")
    preview = tidying.prepare(typed)
    assert preview.path.as_posix() == BATCH.as_posix()
    report = tidying.run(typed, preview.fingerprint, StopOrSkip.STOP, watch)
    assert report.path.as_posix() == BATCH.as_posix()
    assert [p.as_posix() for p in report.changed] == [BATCH.as_posix()]


def test_publish_typed_in_another_case_is_still_not_tidied(
    tidying: Tidying, batch: Path
) -> None:
    write(batch / "PUBLISH" / "a.jpg")
    typed = darkroom_path("Camera/2026/2026-10 Walk/publish")
    assert tidying.prepare(typed).photos == 0


def _photo_and_its_files(batch: Path) -> None:
    for name in ("a.raf", "a.jpg", "a.xmp", "a.raf.dop", "b.jpg"):
        write(batch / name, name)


def test_a_photo_counts_once_and_its_files_are_counted(
    tidying: Tidying, batch: Path, watch
) -> None:
    _photo_and_its_files(batch)
    preview = tidying.prepare(BATCH)
    assert (preview.photos, preview.videos, preview.files) == (2, 0, 5)
    report = _agree_and_run(tidying, watch)
    assert (report.photos_moved, report.files_moved) == (2, 5)


def test_a_clashing_photo_is_skipped_whole(
    tidying: Tidying, batch: Path, watch, fake_run_log: FakeRunLog
) -> None:
    _photo_and_its_files(batch)
    write(batch / "PHOTOS" / "a.raf.dop", "older")
    report = _agree_and_run(tidying, watch, choice=StopOrSkip.SKIP)
    assert (report.photos_moved, report.files_moved, report.skipped) == (1, 1, 1)
    assert {p.name for p in batch.iterdir() if p.is_file()} == {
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
    tidying: Tidying, batch: Path, watch
) -> None:
    _photo_and_its_files(batch)
    write(batch / "PHOTOS" / "a.raf.dop", "older")
    report = _agree_and_run(tidying, watch, choice=StopOrSkip.STOP)
    assert (report.not_reached, report.files_moved) == (5, 0)


def test_a_photo_stopped_halfway_is_not_counted_as_moved(
    tidying: Tidying, batch: Path, watch
) -> None:
    _photo_and_its_files(batch)
    watch.cancel_after = 3
    report = _agree_and_run(tidying, watch)
    assert (report.photos_moved, report.files_moved, report.not_reached) == (0, 3, 2)


def test_files_that_go_beside_the_tidied_folder_change_the_one_above(
    tidying: Tidying, batch: Path, watch
) -> None:
    """A video in PHOTOS goes to the VIDEOS next to it, outside PHOTOS."""
    write(batch / "PHOTOS" / "clip.mp4")

    report = _agree_and_run(tidying, watch, BATCH / "PHOTOS")

    assert (batch / "VIDEOS" / "clip.mp4").exists()
    assert report.changed == (BATCH,)
