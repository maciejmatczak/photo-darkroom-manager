"""Tests for archiving: the plan's groups, the run and the cleanup after it."""

from pathlib import Path

import pytest
from conftest import link_dir

from photo_darkroom_manager.core.application.archiving import (
    ArchiveBlocker,
    ArchiveClash,
    Archiving,
)
from photo_darkroom_manager.core.domain.archive import Archive
from photo_darkroom_manager.core.domain.darkroom import (
    Darkroom,
    NoSuchFolder,
    NotABatch,
)
from photo_darkroom_manager.core.domain.darkroom_path import darkroom_path
from photo_darkroom_manager.core.domain.runs import (
    Failure,
    Outcome,
    PlanChanged,
    RunInProgress,
    StopOrSkip,
    StoppedOnClashes,
)
from photo_darkroom_manager.core.domain.settings import (
    AreasOverlap,
    AreaUnreachable,
)
from photo_darkroom_manager.core.filesystem.run_lock import RunLock

from ..conftest import RecordingWatch
from .conftest import Areas, FakeRunLog, FakeTransfer, every_file, write

CAMERA = darkroom_path("2026/2026-10 Walk/Camera")


@pytest.fixture
def archiving(
    darkroom: Darkroom,
    areas: Areas,
    transfer: FakeTransfer,
    fake_run_log: FakeRunLog,
    run_lock: RunLock,
) -> Archiving:
    archive = Archive(areas.archive)
    return Archiving(darkroom, archive, transfer, fake_run_log, run_lock)


@pytest.fixture
def camera(areas: Areas) -> Path:
    folder = areas.darkroom / CAMERA
    folder.mkdir(parents=True)
    return folder


@pytest.fixture
def archived(areas: Areas) -> Path:
    return areas.archive / "2026" / "2026-10 Walk" / "Camera"


def _agree_and_run(archiving: Archiving, watch, choice=StopOrSkip.STOP, path=CAMERA):
    preview = archiving.prepare(path)
    return archiving.run(path, preview.fingerprint, choice, watch)


def test_the_preview_counts_files_and_creates_nothing(
    archiving: Archiving, camera: Path, archived: Path, areas: Areas
) -> None:
    write(camera / "PHOTOS" / "a.jpg")
    write(camera / "b.txt")
    preview = archiving.prepare(CAMERA)
    assert (preview.path, preview.archive_path) == (CAMERA, archived)
    assert (preview.files, preview.already_there) == (2, 0)
    assert (preview.clashes, preview.blockers) == ((), ())
    assert preview.needs_confirmation
    assert list(areas.archive.iterdir()) == []


@pytest.mark.parametrize("path", ["", "2026"])
def test_a_path_above_a_batch_is_refused(archiving: Archiving, path: str) -> None:
    with pytest.raises(NotABatch):
        archiving.prepare(darkroom_path(path))


def test_an_unreachable_archive_is_refused(
    darkroom: Darkroom,
    areas: Areas,
    transfer: FakeTransfer,
    fake_run_log: FakeRunLog,
    run_lock: RunLock,
    camera: Path,
) -> None:
    offline = Archive(areas.archive / "offline")
    archiving = Archiving(darkroom, offline, transfer, fake_run_log, run_lock)
    with pytest.raises(AreaUnreachable, match="archive"):
        archiving.prepare(CAMERA)


def test_an_archive_that_links_into_the_darkroom_is_refused(
    darkroom: Darkroom,
    areas: Areas,
    transfer: FakeTransfer,
    fake_run_log: FakeRunLog,
    run_lock: RunLock,
    camera: Path,
    tmp_path: Path,
) -> None:
    link_dir(tmp_path / "linked", areas.darkroom)
    linked = Archive(tmp_path / "linked")
    archiving = Archiving(darkroom, linked, transfer, fake_run_log, run_lock)
    with pytest.raises(AreasOverlap, match="archive"):
        archiving.prepare(CAMERA)


def test_a_whole_device_folder_is_archived_and_its_folders_removed(
    archiving: Archiving, camera: Path, archived: Path, watch
) -> None:
    write(camera / "PHOTOS" / "a.jpg")
    write(camera / "b.txt")
    report = _agree_and_run(archiving, watch)
    assert (archived / "PHOTOS" / "a.jpg").is_file()
    assert (archived / "b.txt").is_file()
    assert not camera.exists()
    assert (report.archived, report.skipped, report.kept_folders) == (2, 0, ())
    assert report.changed == (darkroom_path(""),)  # nothing else was in the year


def test_a_subfolder_keeps_its_path_below_the_batch(
    archiving: Archiving, camera: Path, archived: Path, watch
) -> None:
    write(camera / "Selects" / "Day1" / "a.jpg")
    path = CAMERA / "Selects" / "Day1"
    preview = archiving.prepare(path)
    assert preview.archive_path == archived / "Selects" / "Day1"
    _agree_and_run(archiving, watch, path=path)
    assert (archived / "Selects" / "Day1" / "a.jpg").is_file()


def test_a_name_the_archive_holds_is_a_clash_ignoring_case(
    archiving: Archiving, camera: Path, archived: Path
) -> None:
    write(camera / "a.jpg", "new")
    write(archived / "A.JPG", "old")
    preview = archiving.prepare(CAMERA)
    assert preview.clashes == (ArchiveClash(CAMERA / "a.jpg", archived / "A.JPG"),)
    assert (preview.files, preview.needs_confirmation) == (0, False)


def test_the_same_content_is_already_there(
    archiving: Archiving, camera: Path, archived: Path, watch
) -> None:
    write(camera / "a.jpg", "same")
    write(archived / "a.jpg", "same")
    preview = archiving.prepare(CAMERA)
    assert (preview.files, preview.already_there, preview.clashes) == (0, 1, ())
    report = archiving.run(CAMERA, preview.fingerprint, StopOrSkip.STOP, watch)
    assert report.archived == 1
    assert not (camera / "a.jpg").exists()


def test_a_file_where_a_folder_must_go_blocks_what_is_below(
    archiving: Archiving, camera: Path, archived: Path
) -> None:
    write(camera / "PHOTOS" / "a.jpg")
    write(camera / "PHOTOS" / "b.jpg")
    write(camera / "c.jpg")
    write(archived / "photos", "a file")
    preview = archiving.prepare(CAMERA)
    assert preview.blockers == (ArchiveBlocker(archived / "photos", 2),)
    assert preview.files == 1


def test_stop_on_clashes_is_refused_and_changes_nothing(
    archiving: Archiving,
    areas: Areas,
    camera: Path,
    archived: Path,
    watch,
    fake_run_log: FakeRunLog,
) -> None:
    write(camera / "a.jpg", "new")
    write(camera / "b.jpg")
    write(archived / "a.jpg", "old")
    before = every_file(areas)
    with pytest.raises(StoppedOnClashes):
        _agree_and_run(archiving, watch, StopOrSkip.STOP)
    assert fake_run_log.started == []
    assert every_file(areas) == before


def test_stop_with_only_blocked_files_is_refused_too(
    archiving: Archiving, areas: Areas, camera: Path, archived: Path, watch
) -> None:
    write(camera / "PHOTOS" / "a.jpg")
    write(camera / "b.jpg")
    write(archived / "PHOTOS", "a file")
    before = every_file(areas)
    with pytest.raises(StoppedOnClashes):
        _agree_and_run(archiving, watch, StopOrSkip.STOP)
    assert every_file(areas) == before


def test_skip_archives_the_rest_and_keeps_the_clashes(
    archiving: Archiving, camera: Path, archived: Path, watch
) -> None:
    write(camera / "a.jpg", "new")
    write(camera / "b.jpg")
    write(camera / "PHOTOS" / "c.jpg")
    write(archived / "a.jpg", "old")
    write(archived / "PHOTOS", "a file")
    report = _agree_and_run(archiving, watch, StopOrSkip.SKIP)
    assert (report.archived, report.skipped) == (1, 2)
    assert (archived / "a.jpg").read_text(encoding="utf-8") == "old"
    assert sorted(p.name for p in camera.rglob("*.jpg")) == ["a.jpg", "c.jpg"]


def test_a_folder_held_open_is_kept_and_reported(
    archiving: Archiving, camera: Path, watch, transfer: FakeTransfer
) -> None:
    write(camera / "a.jpg")
    transfer.kept = [camera]
    report = _agree_and_run(archiving, watch)
    assert report.kept_folders == (camera,)
    assert transfer.removed_under == [camera]


def test_failures_are_named_in_the_darkroom(
    archiving: Archiving, camera: Path, watch, transfer: FakeTransfer
) -> None:
    write(camera / "a.jpg")
    transfer.fail["a.jpg"] = "NAS gone"
    report = _agree_and_run(archiving, watch)
    assert report.failed == (Failure(CAMERA / "a.jpg", "NAS gone"),)
    assert camera.is_dir()


def test_a_changed_folder_is_refused(
    archiving: Archiving, camera: Path, watch, transfer: FakeTransfer
) -> None:
    write(camera / "a.jpg")
    preview = archiving.prepare(CAMERA)
    write(camera / "late.jpg")
    with pytest.raises(PlanChanged):
        archiving.run(CAMERA, preview.fingerprint, StopOrSkip.STOP, watch)
    assert transfer.runs == []


def test_a_second_run_at_once_is_refused(
    archiving: Archiving, camera: Path, watch, run_lock: RunLock
) -> None:
    write(camera / "a.jpg")
    preview = archiving.prepare(CAMERA)
    with run_lock.held("publish"), pytest.raises(RunInProgress):
        archiving.run(CAMERA, preview.fingerprint, StopOrSkip.STOP, watch)


def test_a_missing_batch_is_refused_naming_it(
    archiving: Archiving, areas: Areas
) -> None:
    with pytest.raises(NoSuchFolder, match="2026-10 Walk"):
        archiving.prepare(CAMERA)
    assert list(areas.archive.iterdir()) == []


def test_a_batch_typed_in_another_case_archives_as_spelled_on_disk(
    archiving: Archiving, camera: Path, archived: Path, watch
) -> None:
    write(camera / "a.jpg")
    typed = darkroom_path("2026/2026-10 walk/camera")
    preview = archiving.prepare(typed)
    assert preview.path.as_posix() == CAMERA.as_posix()
    assert str(preview.archive_path) == str(archived)
    report = archiving.run(typed, preview.fingerprint, StopOrSkip.STOP, watch)
    assert report.path.as_posix() == CAMERA.as_posix()
    assert str(report.archive_path) == str(archived)


def test_the_run_log_is_named_by_the_folder_and_records_the_target(
    archiving: Archiving,
    camera: Path,
    archived: Path,
    fake_run_log: FakeRunLog,
    watch,
) -> None:
    write(camera / "a.jpg")
    _agree_and_run(archiving, watch)
    assert fake_run_log.started == [("archive", CAMERA)]
    (started,) = fake_run_log.lines.events("archive_started")
    assert started["archive"] == str(archived)


def test_the_preview_says_how_much_of_it_is_still_in_publish(
    archiving: Archiving, camera: Path, archived: Path
) -> None:
    write(camera / "PHOTOS" / "a.jpg")
    write(camera / "publish" / "a.jpg")
    write(camera / "publish" / "web" / "a.jpg")
    write(camera / "publish" / "there.jpg", "same")
    write(camera / "publish" / "taken.jpg", "ours")
    write(archived / "publish" / "there.jpg", "same")
    write(archived / "publish" / "taken.jpg", "theirs")
    preview = archiving.prepare(CAMERA)
    assert preview.from_publish == 3
    assert archiving.prepare(CAMERA / "PHOTOS").from_publish == 0


def test_clashes_and_blockers_together(
    archiving: Archiving, camera: Path, archived: Path, watch
) -> None:
    write(camera / "a.jpg", "new")
    write(camera / "PHOTOS" / "b.jpg", "b")
    write(camera / "c.jpg", "c")
    write(archived / "a.jpg", "old")
    write(archived / "PHOTOS", "a file")
    preview = archiving.prepare(CAMERA)
    assert (preview.files, len(preview.clashes)) == (1, 1)
    assert preview.blockers == (ArchiveBlocker(archived / "PHOTOS", 1),)
    report = archiving.run(CAMERA, preview.fingerprint, StopOrSkip.SKIP, watch)
    assert (report.archived, report.skipped, report.not_reached) == (1, 2, 0)
    assert (camera / "a.jpg").read_text(encoding="utf-8") == "new"
    assert (camera / "PHOTOS" / "b.jpg").read_text(encoding="utf-8") == "b"
    assert (archived / "PHOTOS").read_text(encoding="utf-8") == "a file"


def test_only_clashes_and_blockers_need_no_confirmation(
    archiving: Archiving, camera: Path, archived: Path
) -> None:
    write(camera / "PHOTOS" / "b.jpg")
    write(archived / "PHOTOS", "a file")
    preview = archiving.prepare(CAMERA)
    assert (preview.files, preview.needs_confirmation) == (0, False)


WALK = darkroom_path("2026/2026-10 Walk")


def _walk(areas: Areas) -> Path:
    """Two devices with files and one with nothing but an empty PUBLISH."""
    walk = areas.darkroom / WALK
    write(walk / "Camera" / "PHOTOS" / "a.jpg", "camera")
    write(walk / "Phone" / "PUBLISH" / "a.jpg", "phone")
    (walk / "Drone" / "PUBLISH").mkdir(parents=True)
    return walk


def test_a_whole_batch_is_archived_and_an_empty_year_goes_too(
    archiving: Archiving, areas: Areas, watch
) -> None:
    _walk(areas)
    preview = archiving.prepare(WALK)
    assert preview.devices == ("Camera", "Drone", "Phone")
    assert preview.archive_path == areas.archive / "2026" / "2026-10 Walk"
    assert (preview.files, preview.from_publish, preview.left_alone) == (2, 1, ())

    report = _agree_and_run(archiving, watch, path=WALK)

    kept = areas.archive / "2026" / "2026-10 Walk"
    assert (kept / "Camera" / "PHOTOS" / "a.jpg").read_text() == "camera"
    assert (kept / "Phone" / "PUBLISH" / "a.jpg").read_text() == "phone"
    assert list(areas.darkroom.iterdir()) == []
    assert report.changed == (darkroom_path(""),)


def test_archiving_one_device_leaves_the_others_even_empty_ones(
    archiving: Archiving, areas: Areas, watch
) -> None:
    walk = _walk(areas)
    _agree_and_run(archiving, watch)
    report = _agree_and_run(archiving, watch, path=darkroom_path(f"{WALK}/Phone"))
    assert [p.name for p in walk.iterdir()] == ["Drone"]
    assert (walk / "Drone" / "PUBLISH").is_dir()
    assert report.changed == (WALK,)


def test_the_last_device_takes_the_batch_and_not_a_year_in_use(
    archiving: Archiving, areas: Areas, watch
) -> None:
    write(areas.darkroom / CAMERA / "a.jpg")
    (areas.darkroom / "2026" / "2026-11").mkdir()
    report = _agree_and_run(archiving, watch)
    assert [p.name for p in (areas.darkroom / "2026").iterdir()] == ["2026-11"]
    assert report.changed == (darkroom_path("2026"),)


def test_what_has_no_device_stays_with_the_batch_and_is_named(
    archiving: Archiving, areas: Areas, watch
) -> None:
    walk = _walk(areas)
    write(walk / "loose.jpg", "loose")
    write(walk / "PHOTOS" / "b.jpg", "odd")

    report = _agree_and_run(archiving, watch, path=WALK)

    assert report.archived == 2
    assert [left.file for left in report.left_alone] == [WALK, WALK / "PHOTOS"]
    assert (walk / "loose.jpg").read_text() == "loose"
    assert (walk / "PHOTOS" / "b.jpg").read_text() == "odd"
    assert sorted(p.name for p in walk.iterdir()) == ["PHOTOS", "loose.jpg"]


@pytest.mark.parametrize("then", [WALK, CAMERA])
def test_a_stopped_archive_of_a_batch_goes_on_from_either_level(
    archiving: Archiving, areas: Areas, then
) -> None:
    for n in range(4):
        write(areas.darkroom / CAMERA / f"{n}.jpg", str(n))
    report = _agree_and_run(archiving, RecordingWatch(cancel_after=2), path=WALK)
    assert (report.archived, report.not_reached) == (2, 2)

    _agree_and_run(archiving, RecordingWatch(), path=then)

    kept = areas.archive / CAMERA
    assert sorted(p.read_text() for p in kept.iterdir()) == ["0", "1", "2", "3"]
    assert list(areas.darkroom.iterdir()) == []


def test_a_linked_year_is_not_removed(
    archiving: Archiving, areas: Areas, tmp_path: Path, watch
) -> None:
    elsewhere = tmp_path / "other drive"
    write(elsewhere / "2026-10 Walk" / "Camera" / "a.jpg")
    link_dir(areas.darkroom / "2026", elsewhere)
    _agree_and_run(archiving, watch)
    assert list(elsewhere.iterdir()) == []
    assert (areas.darkroom / "2026").is_dir()


@pytest.mark.parametrize(
    ("fail", "cancel_after", "outcome"),
    [
        (False, None, Outcome.DONE),
        (True, None, Outcome.FAILED),
        (False, 1, Outcome.STOPPED),
        (True, 1, Outcome.STOPPED),
    ],
)
def test_the_report_says_how_the_run_ended(
    archiving: Archiving,
    camera: Path,
    watch,
    transfer: FakeTransfer,
    fail: bool,
    cancel_after: int | None,
    outcome: Outcome,
) -> None:
    write(camera / "a.jpg")
    write(camera / "b.jpg")
    if fail:
        transfer.fail["a.jpg"] = "NAS gone"
    watch.cancel_after = cancel_after
    assert _agree_and_run(archiving, watch).outcome is outcome
