"""Tests for renaming: kept parts, refusals, and the folder rename."""

from pathlib import Path

import pytest

from photo_darkroom_manager.core.application.renaming import Renaming
from photo_darkroom_manager.core.domain.batch import BatchDate, InvalidName, NameChange
from photo_darkroom_manager.core.domain.darkroom import (
    Darkroom,
    NameTaken,
    NoSuchFolder,
    NotABatch,
)
from photo_darkroom_manager.core.domain.darkroom_path import darkroom_path
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint
from photo_darkroom_manager.core.domain.runs import PlanChanged, RunInProgress
from photo_darkroom_manager.core.filesystem.run_lock import RunLock

from .conftest import Areas, write

BATCH = darkroom_path("Camera/2026/2026-10 Walk")


@pytest.fixture
def renaming(darkroom: Darkroom, run_lock: RunLock) -> Renaming:
    return Renaming(darkroom, run_lock)


@pytest.fixture
def batch(areas: Areas) -> Path:
    folder = areas.darkroom / BATCH
    folder.mkdir(parents=True)
    write(folder / "a.jpg")
    return folder


def _rename(renaming: Renaming, change: NameChange, path=BATCH):
    preview = renaming.prepare(path, change)
    return renaming.run(path, change, preview.fingerprint)


def test_the_preview_shows_both_paths(renaming: Renaming, batch: Path) -> None:
    preview = renaming.prepare(BATCH, NameChange(title="Hike"))
    assert preview.path == BATCH
    assert preview.new_path == darkroom_path("Camera/2026/2026-10 Hike")
    assert preview.needs_confirmation
    assert not preview.unchanged
    assert batch.is_dir()


def test_the_same_name_needs_no_confirmation_and_changes_nothing(
    renaming: Renaming, batch: Path
) -> None:
    change = NameChange(title="Walk")
    preview = renaming.prepare(BATCH, change)
    assert preview.unchanged
    assert not preview.needs_confirmation
    report = renaming.run(BATCH, change, preview.fingerprint)
    assert (report.new_path, report.changed) == (BATCH, ())


def test_the_run_renames_the_folder(
    renaming: Renaming, batch: Path, areas: Areas
) -> None:
    report = _rename(renaming, NameChange(title="Hike"))
    new = areas.darkroom / "Camera/2026/2026-10 Hike"
    assert (new / "a.jpg").is_file()
    assert not batch.exists()
    assert report.new_path == darkroom_path("Camera/2026/2026-10 Hike")
    assert report.changed == (darkroom_path("Camera/2026"),)


def test_a_new_year_moves_the_batch_and_creates_the_year(
    renaming: Renaming, batch: Path, areas: Areas
) -> None:
    report = _rename(renaming, NameChange(date=BatchDate(2027, 1, 3)))
    assert (areas.darkroom / "Camera/2027/2027-01-03 Walk/a.jpg").is_file()
    assert report.changed == (
        darkroom_path("Camera/2026"),
        darkroom_path("Camera/2027"),
    )


def test_the_title_can_be_dropped(renaming: Renaming, batch: Path) -> None:
    preview = renaming.prepare(BATCH, NameChange(drop_title=True))
    assert preview.new_path == darkroom_path("Camera/2026/2026-10")


def test_changing_only_the_case_is_allowed(
    renaming: Renaming, batch: Path, areas: Areas
) -> None:
    report = _rename(renaming, NameChange(title="WALK"))
    assert [p.name for p in (areas.darkroom / "Camera/2026").iterdir()] == [
        "2026-10 WALK"
    ]
    assert report.new_path.name == "2026-10 WALK"


def test_a_name_taken_ignoring_case_is_refused(
    renaming: Renaming, batch: Path, areas: Areas
) -> None:
    (areas.darkroom / "Camera/2026/2026-10 hike").mkdir()
    with pytest.raises(NameTaken) as taken:
        renaming.prepare(BATCH, NameChange(title="Hike"))
    assert taken.value.taken_by == darkroom_path("Camera/2026/2026-10 hike")


def test_a_file_where_the_year_must_go_is_refused(
    renaming: Renaming, batch: Path, areas: Areas
) -> None:
    write(areas.darkroom / "Camera" / "2027")
    with pytest.raises(NameTaken):
        renaming.prepare(BATCH, NameChange(date=BatchDate(2027, 1)))


def test_an_invalid_title_is_refused(renaming: Renaming, batch: Path) -> None:
    with pytest.raises(InvalidName):
        renaming.prepare(BATCH, NameChange(title="no/slash"))


def test_a_path_that_is_not_a_batch_is_refused(
    renaming: Renaming, areas: Areas
) -> None:
    (areas.darkroom / "Camera/2026").mkdir(parents=True)
    with pytest.raises(NotABatch):
        renaming.prepare(darkroom_path("Camera/2026"), NameChange(title="x"))


def test_a_missing_batch_is_refused(renaming: Renaming) -> None:
    with pytest.raises(NoSuchFolder):
        renaming.prepare(BATCH, NameChange(title="Hike"))


def test_a_name_taken_since_the_preview_is_refused(
    renaming: Renaming, batch: Path, areas: Areas
) -> None:
    change = NameChange(title="Hike")
    preview = renaming.prepare(BATCH, change)
    (areas.darkroom / "Camera/2026/2026-10 Hike").mkdir()
    with pytest.raises(NameTaken):
        renaming.run(BATCH, change, preview.fingerprint)
    assert batch.is_dir()


def test_another_change_than_agreed_is_refused(renaming: Renaming, batch: Path) -> None:
    preview = renaming.prepare(BATCH, NameChange(title="Hike"))
    with pytest.raises(PlanChanged):
        renaming.run(BATCH, NameChange(title="Trip"), preview.fingerprint)
    with pytest.raises(PlanChanged):
        renaming.run(BATCH, NameChange(title="Hike"), Fingerprint("000000000000"))
    assert batch.is_dir()


def test_a_second_run_at_once_is_refused(
    renaming: Renaming, batch: Path, run_lock: RunLock
) -> None:
    change = NameChange(title="Hike")
    preview = renaming.prepare(BATCH, change)
    with run_lock.held("tidy"), pytest.raises(RunInProgress):
        renaming.run(BATCH, change, preview.fingerprint)
    assert batch.is_dir()


def test_a_batch_typed_in_another_case_is_renamed_as_spelled_on_disk(
    renaming: Renaming, batch: Path, areas: Areas
) -> None:
    typed = darkroom_path("camera/2026/2026-10 walk")
    preview = renaming.prepare(typed, NameChange(title="Hike"))
    assert preview.path.as_posix() == BATCH.as_posix()
    assert preview.new_path.as_posix() == "Camera/2026/2026-10 Hike"
    report = renaming.run(typed, NameChange(title="Hike"), preview.fingerprint)
    assert report.path.as_posix() == BATCH.as_posix()
    assert [p.name for p in (areas.darkroom / "Camera" / "2026").iterdir()] == [
        "2026-10 Hike"
    ]
