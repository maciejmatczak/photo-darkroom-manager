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
    STOPPED_ON_CLASHES,
    Failure,
    PlanChanged,
    RunInProgress,
    StopOrSkip,
)
from photo_darkroom_manager.core.domain.settings import (
    AreasOverlap,
    AreaUnreachable,
)
from photo_darkroom_manager.core.filesystem.run_lock import RunLock

from .conftest import Areas, FakeRunLog, FakeTransfer, write

BATCH = darkroom_path("Camera/2026/2026-10 Walk")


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
def batch(areas: Areas) -> Path:
    folder = areas.darkroom / BATCH
    folder.mkdir(parents=True)
    return folder


@pytest.fixture
def archived(areas: Areas) -> Path:
    return areas.archive / "2026" / "2026-10 Walk" / "Camera"


def _agree_and_run(archiving: Archiving, watch, choice=StopOrSkip.STOP, path=BATCH):
    preview = archiving.prepare(path)
    return archiving.run(path, preview.fingerprint, choice, watch)


def test_the_preview_counts_files_and_creates_nothing(
    archiving: Archiving, batch: Path, archived: Path, areas: Areas
) -> None:
    write(batch / "PHOTOS" / "a.jpg")
    write(batch / "b.txt")
    preview = archiving.prepare(BATCH)
    assert (preview.path, preview.archive_path) == (BATCH, archived)
    assert (preview.files, preview.already_there) == (2, 0)
    assert (preview.clashes, preview.blockers) == ((), ())
    assert preview.needs_confirmation
    assert list(areas.archive.iterdir()) == []


def test_a_path_above_a_batch_is_refused(archiving: Archiving) -> None:
    with pytest.raises(NotABatch):
        archiving.prepare(darkroom_path("Camera/2026"))


def test_an_unreachable_archive_is_refused(
    darkroom: Darkroom,
    areas: Areas,
    transfer: FakeTransfer,
    fake_run_log: FakeRunLog,
    run_lock: RunLock,
    batch: Path,
) -> None:
    offline = Archive(areas.archive / "offline")
    archiving = Archiving(darkroom, offline, transfer, fake_run_log, run_lock)
    with pytest.raises(AreaUnreachable, match="archive"):
        archiving.prepare(BATCH)


def test_an_archive_that_links_into_the_darkroom_is_refused(
    darkroom: Darkroom,
    areas: Areas,
    transfer: FakeTransfer,
    fake_run_log: FakeRunLog,
    run_lock: RunLock,
    batch: Path,
    tmp_path: Path,
) -> None:
    link_dir(tmp_path / "linked", areas.darkroom)
    linked = Archive(tmp_path / "linked")
    archiving = Archiving(darkroom, linked, transfer, fake_run_log, run_lock)
    with pytest.raises(AreasOverlap, match="archive"):
        archiving.prepare(BATCH)


def test_a_whole_batch_is_archived_and_its_folders_removed(
    archiving: Archiving, batch: Path, archived: Path, watch
) -> None:
    write(batch / "PHOTOS" / "a.jpg")
    write(batch / "b.txt")
    report = _agree_and_run(archiving, watch)
    assert (archived / "PHOTOS" / "a.jpg").is_file()
    assert (archived / "b.txt").is_file()
    assert not batch.exists()
    assert (report.archived, report.skipped, report.kept_folders) == (2, 0, ())
    assert report.changed == (darkroom_path("Camera/2026"),)


def test_a_subfolder_keeps_its_path_below_the_batch(
    archiving: Archiving, batch: Path, archived: Path, watch
) -> None:
    write(batch / "Selects" / "Day1" / "a.jpg")
    path = BATCH / "Selects" / "Day1"
    preview = archiving.prepare(path)
    assert preview.archive_path == archived / "Selects" / "Day1"
    _agree_and_run(archiving, watch, path=path)
    assert (archived / "Selects" / "Day1" / "a.jpg").is_file()


def test_a_name_the_archive_holds_is_a_clash_ignoring_case(
    archiving: Archiving, batch: Path, archived: Path
) -> None:
    write(batch / "a.jpg", "new")
    write(archived / "A.JPG", "old")
    preview = archiving.prepare(BATCH)
    assert preview.clashes == (ArchiveClash(BATCH / "a.jpg", archived / "A.JPG"),)
    assert (preview.files, preview.needs_confirmation) == (0, False)


def test_the_same_content_is_already_there(
    archiving: Archiving, batch: Path, archived: Path, watch
) -> None:
    write(batch / "a.jpg", "same")
    write(archived / "a.jpg", "same")
    preview = archiving.prepare(BATCH)
    assert (preview.files, preview.already_there, preview.clashes) == (0, 1, ())
    report = archiving.run(BATCH, preview.fingerprint, StopOrSkip.STOP, watch)
    assert report.archived == 1
    assert not (batch / "a.jpg").exists()


def test_a_file_where_a_folder_must_go_blocks_what_is_below(
    archiving: Archiving, batch: Path, archived: Path
) -> None:
    write(batch / "PHOTOS" / "a.jpg")
    write(batch / "PHOTOS" / "b.jpg")
    write(batch / "c.jpg")
    write(archived / "photos", "a file")
    preview = archiving.prepare(BATCH)
    assert preview.blockers == (ArchiveBlocker(archived / "photos", 2),)
    assert preview.files == 1


def test_stop_on_clashes_moves_nothing(
    archiving: Archiving,
    batch: Path,
    archived: Path,
    watch,
    fake_run_log: FakeRunLog,
) -> None:
    write(batch / "a.jpg", "new")
    write(batch / "b.jpg")
    write(archived / "a.jpg", "old")
    report = _agree_and_run(archiving, watch, StopOrSkip.STOP)
    assert (report.stopped, report.not_reached, report.archived) == (
        STOPPED_ON_CLASHES,
        2,
        0,
    )
    assert fake_run_log.started == []
    assert (batch / "b.jpg").exists()


def test_skip_archives_the_rest_and_keeps_the_clashes(
    archiving: Archiving, batch: Path, archived: Path, watch
) -> None:
    write(batch / "a.jpg", "new")
    write(batch / "b.jpg")
    write(batch / "PHOTOS" / "c.jpg")
    write(archived / "a.jpg", "old")
    write(archived / "PHOTOS", "a file")
    report = _agree_and_run(archiving, watch, StopOrSkip.SKIP)
    assert (report.archived, report.skipped) == (1, 2)
    assert (archived / "a.jpg").read_text(encoding="utf-8") == "old"
    assert sorted(p.name for p in batch.rglob("*.jpg")) == ["a.jpg", "c.jpg"]


def test_a_folder_held_open_is_kept_and_reported(
    archiving: Archiving, batch: Path, watch, transfer: FakeTransfer
) -> None:
    write(batch / "a.jpg")
    transfer.kept = [batch]
    report = _agree_and_run(archiving, watch)
    assert report.kept_folders == (batch,)
    assert transfer.removed_under == [batch]


def test_failures_are_named_in_the_darkroom(
    archiving: Archiving, batch: Path, watch, transfer: FakeTransfer
) -> None:
    write(batch / "a.jpg")
    transfer.fail["a.jpg"] = "NAS gone"
    report = _agree_and_run(archiving, watch)
    assert report.failed == (Failure(BATCH / "a.jpg", "NAS gone"),)
    assert batch.is_dir()


def test_a_changed_folder_is_refused(
    archiving: Archiving, batch: Path, watch, transfer: FakeTransfer
) -> None:
    write(batch / "a.jpg")
    preview = archiving.prepare(BATCH)
    write(batch / "late.jpg")
    with pytest.raises(PlanChanged):
        archiving.run(BATCH, preview.fingerprint, StopOrSkip.STOP, watch)
    assert transfer.runs == []


def test_a_second_run_at_once_is_refused(
    archiving: Archiving, batch: Path, watch, run_lock: RunLock
) -> None:
    write(batch / "a.jpg")
    preview = archiving.prepare(BATCH)
    with run_lock.held("publish"), pytest.raises(RunInProgress):
        archiving.run(BATCH, preview.fingerprint, StopOrSkip.STOP, watch)


def test_a_missing_batch_is_refused_naming_it(
    archiving: Archiving, areas: Areas
) -> None:
    with pytest.raises(NoSuchFolder, match="2026-10 Walk"):
        archiving.prepare(BATCH)
    assert list(areas.archive.iterdir()) == []


def test_a_batch_typed_in_another_case_archives_as_spelled_on_disk(
    archiving: Archiving, batch: Path, archived: Path, watch
) -> None:
    write(batch / "a.jpg")
    typed = darkroom_path("camera/2026/2026-10 walk")
    preview = archiving.prepare(typed)
    assert preview.path.as_posix() == BATCH.as_posix()
    assert str(preview.archive_path) == str(archived)
    report = archiving.run(typed, preview.fingerprint, StopOrSkip.STOP, watch)
    assert report.path.as_posix() == BATCH.as_posix()
    assert str(report.archive_path) == str(archived)


def test_the_run_log_is_named_by_the_folder_and_records_the_target(
    archiving: Archiving,
    batch: Path,
    archived: Path,
    fake_run_log: FakeRunLog,
    watch,
) -> None:
    write(batch / "a.jpg")
    _agree_and_run(archiving, watch)
    assert fake_run_log.started == [("archive", BATCH)]
    (started,) = fake_run_log.lines.events("archive_started")
    assert started["archive"] == str(archived)


def test_the_preview_says_how_much_of_it_is_still_in_publish(
    archiving: Archiving, batch: Path, archived: Path
) -> None:
    write(batch / "PHOTOS" / "a.jpg")
    write(batch / "publish" / "a.jpg")
    write(batch / "publish" / "web" / "a.jpg")
    write(batch / "publish" / "there.jpg", "same")
    write(batch / "publish" / "taken.jpg", "ours")
    write(archived / "publish" / "there.jpg", "same")
    write(archived / "publish" / "taken.jpg", "theirs")
    preview = archiving.prepare(BATCH)
    assert preview.from_publish == 3
    assert archiving.prepare(BATCH / "PHOTOS").from_publish == 0


def test_clashes_and_blockers_together(
    archiving: Archiving, batch: Path, archived: Path, watch
) -> None:
    write(batch / "a.jpg", "new")
    write(batch / "PHOTOS" / "b.jpg", "b")
    write(batch / "c.jpg", "c")
    write(archived / "a.jpg", "old")
    write(archived / "PHOTOS", "a file")
    preview = archiving.prepare(BATCH)
    assert (preview.files, len(preview.clashes)) == (1, 1)
    assert preview.blockers == (ArchiveBlocker(archived / "PHOTOS", 1),)
    report = archiving.run(BATCH, preview.fingerprint, StopOrSkip.SKIP, watch)
    assert (report.archived, report.skipped, report.not_reached) == (1, 2, 0)
    assert (batch / "a.jpg").read_text(encoding="utf-8") == "new"
    assert (batch / "PHOTOS" / "b.jpg").read_text(encoding="utf-8") == "b"
    assert (archived / "PHOTOS").read_text(encoding="utf-8") == "a file"


def test_only_clashes_and_blockers_need_no_confirmation(
    archiving: Archiving, batch: Path, archived: Path
) -> None:
    write(batch / "PHOTOS" / "b.jpg")
    write(archived / "PHOTOS", "a file")
    preview = archiving.prepare(BATCH)
    assert (preview.files, preview.needs_confirmation) == (0, False)
