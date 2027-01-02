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
from photo_darkroom_manager.core.domain.changes import Archive as ArchiveChange
from photo_darkroom_manager.core.domain.darkroom import (
    Darkroom,
    NoSuchFolder,
    NotABatch,
)
from photo_darkroom_manager.core.domain.darkroom_path import darkroom_path
from photo_darkroom_manager.core.domain.runs import (
    Failure,
    OnClash,
    Outcome,
    StoppedOnClashes,
)
from photo_darkroom_manager.core.domain.settings import (
    AreasOverlap,
    AreaUnreachable,
)
from photo_darkroom_manager.core.domain.unreadable import Unreadable
from photo_darkroom_manager.core.filesystem.content import ComparisonStopped

from ..conftest import RecordingWatch
from .conftest import Areas, FakeRunLog, FakeTransfer, every_file, write

CAMERA = darkroom_path("2026/2026-10 Walk/Camera")


@pytest.fixture
def archiving(
    darkroom: Darkroom,
    areas: Areas,
    transfer: FakeTransfer,
    fake_run_log: FakeRunLog,
) -> Archiving:
    archive = Archive(areas.archive)
    return Archiving(darkroom, archive, transfer, fake_run_log)


@pytest.fixture
def camera(areas: Areas) -> Path:
    folder = areas.darkroom / CAMERA
    folder.mkdir(parents=True)
    return folder


@pytest.fixture
def archived(areas: Areas) -> Path:
    return areas.archive / "2026" / "2026-10 Walk" / "Camera"


def _preview(archiving: Archiving, path=CAMERA):
    return archiving.plan(ArchiveChange(path)).preview


def _run(archiving: Archiving, watch, choice=OnClash.STOP, path=CAMERA):
    return archiving.plan(ArchiveChange(path)).do(choice, watch)


def test_the_preview_counts_files_and_creates_nothing(
    archiving: Archiving, camera: Path, archived: Path, areas: Areas
) -> None:
    write(camera / "PHOTOS" / "a.jpg")
    write(camera / "b.txt")
    preview = _preview(archiving)
    assert (preview.path, preview.archive_path) == (CAMERA, archived)
    assert (preview.files, preview.already_there) == (2, 0)
    assert (preview.clashes, preview.blockers) == ((), ())
    assert preview.needs_confirmation
    assert list(areas.archive.iterdir()) == []


@pytest.mark.parametrize("path", ["", "2026"])
def test_a_path_above_a_batch_is_refused(archiving: Archiving, path: str) -> None:
    with pytest.raises(NotABatch):
        _preview(archiving, darkroom_path(path))


def test_an_unreachable_archive_is_refused(
    darkroom: Darkroom,
    areas: Areas,
    transfer: FakeTransfer,
    fake_run_log: FakeRunLog,
    camera: Path,
) -> None:
    offline = Archive(areas.archive / "offline")
    archiving = Archiving(darkroom, offline, transfer, fake_run_log)
    with pytest.raises(AreaUnreachable, match="archive"):
        _preview(archiving)


def test_an_archive_that_links_into_the_darkroom_is_refused(
    darkroom: Darkroom,
    areas: Areas,
    transfer: FakeTransfer,
    fake_run_log: FakeRunLog,
    camera: Path,
    tmp_path: Path,
) -> None:
    link_dir(tmp_path / "linked", areas.darkroom)
    linked = Archive(tmp_path / "linked")
    archiving = Archiving(darkroom, linked, transfer, fake_run_log)
    with pytest.raises(AreasOverlap, match="archive"):
        _preview(archiving)


def test_a_whole_device_folder_is_archived_and_its_folders_removed(
    archiving: Archiving, camera: Path, archived: Path, watch
) -> None:
    write(camera / "PHOTOS" / "a.jpg")
    write(camera / "b.txt")
    report = _run(archiving, watch)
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
    preview = _preview(archiving, path)
    assert preview.archive_path == archived / "Selects" / "Day1"
    _run(archiving, watch, path=path)
    assert (archived / "Selects" / "Day1" / "a.jpg").is_file()


def test_a_name_the_archive_holds_is_a_clash_ignoring_case(
    archiving: Archiving, camera: Path, archived: Path
) -> None:
    write(camera / "a.jpg", "new")
    write(archived / "A.JPG", "old")
    preview = _preview(archiving)
    assert preview.clashes == (ArchiveClash(CAMERA / "a.jpg", archived / "A.JPG"),)
    assert (preview.files, preview.needs_confirmation) == (0, False)


def test_planning_can_be_stopped_while_files_are_compared(
    archiving: Archiving, camera: Path, areas: Areas
) -> None:
    write(camera / "a.jpg", "same")
    write(areas.archive / CAMERA / "a.jpg", "same")
    before = every_file(areas)
    with pytest.raises(ComparisonStopped):
        archiving.plan(ArchiveChange(CAMERA), lambda: True)
    assert every_file(areas) == before


def test_the_same_content_is_already_there(
    archiving: Archiving, camera: Path, archived: Path, watch
) -> None:
    write(camera / "a.jpg", "same")
    write(archived / "a.jpg", "same")
    preview = _preview(archiving)
    assert (preview.files, preview.already_there, preview.clashes) == (0, 1, ())
    report = _run(archiving, watch)
    assert report.archived == 1
    assert not (camera / "a.jpg").exists()


def test_a_file_where_a_folder_must_go_blocks_what_is_below(
    archiving: Archiving, camera: Path, archived: Path
) -> None:
    write(camera / "PHOTOS" / "a.jpg")
    write(camera / "PHOTOS" / "b.jpg")
    write(camera / "c.jpg")
    write(archived / "photos", "a file")
    preview = _preview(archiving)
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
        _run(archiving, watch, OnClash.STOP)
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
        _run(archiving, watch, OnClash.STOP)
    assert every_file(areas) == before


def test_skip_archives_the_rest_and_keeps_the_clashes(
    archiving: Archiving, camera: Path, archived: Path, watch
) -> None:
    write(camera / "a.jpg", "new")
    write(camera / "b.jpg")
    write(camera / "PHOTOS" / "c.jpg")
    write(archived / "a.jpg", "old")
    write(archived / "PHOTOS", "a file")
    report = _run(archiving, watch, OnClash.SKIP)
    assert (report.archived, report.skipped) == (1, 2)
    assert (archived / "a.jpg").read_text(encoding="utf-8") == "old"
    assert sorted(p.name for p in camera.rglob("*.jpg")) == ["a.jpg", "c.jpg"]


def test_a_folder_held_open_is_kept_and_reported(
    archiving: Archiving, camera: Path, watch, transfer: FakeTransfer
) -> None:
    write(camera / "a.jpg")
    transfer.kept = [camera]
    report = _run(archiving, watch)
    assert report.kept_folders == (camera,)
    assert transfer.removed_under == [camera]


def test_failures_are_named_in_the_darkroom(
    archiving: Archiving, camera: Path, watch, transfer: FakeTransfer
) -> None:
    write(camera / "a.jpg")
    transfer.fail["a.jpg"] = "NAS gone"
    report = _run(archiving, watch)
    assert report.failed == (Failure(CAMERA / "a.jpg", "NAS gone"),)
    assert camera.is_dir()


def test_a_changed_folder_makes_another_plan(
    archiving: Archiving, camera: Path
) -> None:
    write(camera / "a.jpg")
    agreed = _preview(archiving).fingerprint
    assert _preview(archiving).fingerprint == agreed
    write(camera / "late.jpg")
    assert _preview(archiving).fingerprint != agreed


def test_a_missing_batch_is_refused_naming_it(
    archiving: Archiving, areas: Areas
) -> None:
    with pytest.raises(NoSuchFolder, match="2026-10 Walk"):
        _preview(archiving)
    assert list(areas.archive.iterdir()) == []


def test_a_batch_typed_in_another_case_archives_as_spelled_on_disk(
    archiving: Archiving, camera: Path, archived: Path, watch
) -> None:
    write(camera / "a.jpg")
    typed = darkroom_path("2026/2026-10 walk/camera")
    preview = _preview(archiving, typed)
    assert preview.path.as_posix() == CAMERA.as_posix()
    assert str(preview.archive_path) == str(archived)
    report = _run(archiving, watch, OnClash.STOP, typed)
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
    _run(archiving, watch)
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
    preview = _preview(archiving)
    assert preview.from_publish == 3
    assert _preview(archiving, CAMERA / "PHOTOS").from_publish == 0


def test_clashes_and_blockers_together(
    archiving: Archiving, camera: Path, archived: Path, watch
) -> None:
    write(camera / "a.jpg", "new")
    write(camera / "PHOTOS" / "b.jpg", "b")
    write(camera / "c.jpg", "c")
    write(archived / "a.jpg", "old")
    write(archived / "PHOTOS", "a file")
    preview = _preview(archiving)
    assert (preview.files, len(preview.clashes)) == (1, 1)
    assert preview.blockers == (ArchiveBlocker(archived / "PHOTOS", 1),)
    report = _run(archiving, watch, OnClash.SKIP)
    assert (report.archived, report.skipped, report.not_reached) == (1, 2, 0)
    assert (camera / "a.jpg").read_text(encoding="utf-8") == "new"
    assert (camera / "PHOTOS" / "b.jpg").read_text(encoding="utf-8") == "b"
    assert (archived / "PHOTOS").read_text(encoding="utf-8") == "a file"


def test_only_clashes_and_blockers_need_no_confirmation(
    archiving: Archiving, camera: Path, archived: Path
) -> None:
    write(camera / "PHOTOS" / "b.jpg")
    write(archived / "PHOTOS", "a file")
    preview = _preview(archiving)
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
    preview = _preview(archiving, WALK)
    assert preview.devices == ("Camera", "Drone", "Phone")
    assert preview.archive_path == areas.archive / "2026" / "2026-10 Walk"
    assert (preview.files, preview.from_publish, preview.left_alone) == (2, 1, ())

    report = _run(archiving, watch, path=WALK)

    kept = areas.archive / "2026" / "2026-10 Walk"
    assert (kept / "Camera" / "PHOTOS" / "a.jpg").read_text() == "camera"
    assert (kept / "Phone" / "PUBLISH" / "a.jpg").read_text() == "phone"
    assert list(areas.darkroom.iterdir()) == []
    assert report.changed == (darkroom_path(""),)


def test_archiving_one_device_leaves_the_others_even_empty_ones(
    archiving: Archiving, areas: Areas, watch
) -> None:
    walk = _walk(areas)
    _run(archiving, watch)
    report = _run(archiving, watch, path=darkroom_path(f"{WALK}/Phone"))
    assert [p.name for p in walk.iterdir()] == ["Drone"]
    assert (walk / "Drone" / "PUBLISH").is_dir()
    assert report.changed == (WALK,)


def test_the_last_device_takes_the_batch_and_not_a_year_in_use(
    archiving: Archiving, areas: Areas, watch
) -> None:
    write(areas.darkroom / CAMERA / "a.jpg")
    (areas.darkroom / "2026" / "2026-11").mkdir()
    report = _run(archiving, watch)
    assert [p.name for p in (areas.darkroom / "2026").iterdir()] == ["2026-11"]
    assert report.changed == (darkroom_path("2026"),)


def test_what_has_no_device_stays_with_the_batch_and_is_named(
    archiving: Archiving, areas: Areas, watch
) -> None:
    walk = _walk(areas)
    write(walk / "loose.jpg", "loose")
    write(walk / "PHOTOS" / "b.jpg", "odd")

    report = _run(archiving, watch, path=WALK)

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
    report = _run(archiving, RecordingWatch(cancel_after=2), path=WALK)
    assert (report.archived, report.not_reached) == (2, 2)

    _run(archiving, RecordingWatch(), path=then)

    kept = areas.archive / CAMERA
    assert sorted(p.read_text() for p in kept.iterdir()) == ["0", "1", "2", "3"]
    assert list(areas.darkroom.iterdir()) == []


def test_a_linked_year_is_not_removed(
    archiving: Archiving, areas: Areas, tmp_path: Path, watch
) -> None:
    elsewhere = tmp_path / "other drive"
    write(elsewhere / "2026-10 Walk" / "Camera" / "a.jpg")
    link_dir(areas.darkroom / "2026", elsewhere)
    _run(archiving, watch)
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
    assert _run(archiving, watch).outcome is outcome


@pytest.mark.parametrize("closed", ["", "Camera", "Camera/PHOTOS/day"])
def test_nothing_is_left_behind_for_a_folder_that_cannot_be_listed(
    archiving: Archiving,
    camera: Path,
    areas: Areas,
    unlistable: set[Path],
    closed: str,
) -> None:
    write(camera / "PHOTOS" / "day" / "a.jpg")
    write(camera / "b.txt")
    unlistable.add(areas.darkroom / CAMERA.parent / closed)

    # The batch alone need not be listed for one device's folder.
    for path in (CAMERA, CAMERA.parent) if closed else (CAMERA.parent,):
        with pytest.raises(Unreadable, match="cannot be read: no permission"):
            _preview(archiving, path)


def test_a_locked_folder_of_the_archive_is_refused(
    archiving: Archiving, camera: Path, archived: Path, locked
) -> None:
    write(camera / "a.jpg")
    write(archived / "old.jpg")
    locked(archived)

    with pytest.raises(Unreadable, match="cannot be read: no permission"):
        _preview(archiving)


def _walk_with_a_project(areas: Areas) -> tuple[Archiving, Path]:
    walk = _walk(areas)
    write(walk / "Resolve" / "cut.drp")
    (areas.darkroom / "2026" / "2026-10 Walk" / "PHOTOS").mkdir()
    darkroom = Darkroom(areas.darkroom, ("Camera", "Drone", "Phone"))
    archive = Archive(areas.archive)
    archiving = Archiving(
        darkroom, archive, FakeTransfer(), FakeRunLog(areas.app / "runs", None)
    )
    return archiving, walk


@pytest.mark.parametrize(
    ("folder", "staying"),
    [
        ("Camera", ("Drone", "Phone", "Resolve")),
        ("Resolve", ("Camera", "Drone", "Phone")),
        ("Camera/PHOTOS", ()),
        ("", ()),
    ],
)
def test_the_preview_names_what_stays_of_the_batch(
    areas: Areas, folder: str, staying: tuple[str, ...]
) -> None:
    archiving, _ = _walk_with_a_project(areas)
    path = darkroom_path(f"{WALK}/{folder}".rstrip("/"))

    assert _preview(archiving, path).staying == staying


def test_what_stays_is_of_the_folder_however_it_is_typed(areas: Areas) -> None:
    archiving, _ = _walk_with_a_project(areas)

    preview = _preview(archiving, darkroom_path("2026/2026-10 WALK/camera"))

    assert preview.staying == ("Drone", "Phone", "Resolve")


def test_the_report_says_what_the_preview_said_stays(
    archiving: Archiving, areas: Areas, watch
) -> None:
    walk = _walk(areas)
    planned = archiving.plan(ArchiveChange(CAMERA))
    (walk / "Tablet").mkdir()

    report = planned.do(OnClash.STOP, watch)

    assert report.staying == planned.preview.staying == ("Drone", "Phone")


def test_another_folder_appearing_does_not_make_another_plan(
    archiving: Archiving, areas: Areas
) -> None:
    walk = _walk(areas)
    before = _preview(archiving)
    (walk / "Tablet").mkdir()

    after = _preview(archiving)

    assert after.staying == ("Drone", "Phone", "Tablet")
    assert after.fingerprint == before.fingerprint
