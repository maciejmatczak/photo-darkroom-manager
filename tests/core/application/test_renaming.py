"""Tests for renaming: kept parts, refusals, and the folder rename."""

from pathlib import Path

import pytest

from photo_darkroom_manager.core.application.renaming import Renaming
from photo_darkroom_manager.core.domain.batch import BatchDate, InvalidName, NameChange
from photo_darkroom_manager.core.domain.changes import Rename
from photo_darkroom_manager.core.domain.darkroom import (
    Darkroom,
    NameTaken,
    NoSuchFolder,
    NotABatch,
)
from photo_darkroom_manager.core.domain.darkroom_path import (
    DarkroomPath,
    darkroom_path,
)
from photo_darkroom_manager.core.domain.runs import OnClash, Outcome
from photo_darkroom_manager.core.domain.unreadable import Unreadable

from ..conftest import RecordingWatch
from .conftest import Areas, write

BATCH = darkroom_path("2026/2026-10 Walk")


@pytest.fixture
def renaming(darkroom: Darkroom) -> Renaming:
    return Renaming(darkroom)


@pytest.fixture
def batch(areas: Areas) -> Path:
    folder = areas.darkroom / BATCH
    folder.mkdir(parents=True)
    write(folder / "Camera" / "a.jpg")
    write(folder / "Phone" / "b.jpg")
    return folder


def _preview(renaming: Renaming, change: NameChange, path=BATCH):
    return renaming.plan(Rename(path, change)).preview


def _rename(renaming: Renaming, change: NameChange, path=BATCH):
    planned = renaming.plan(Rename(path, change))
    return planned.do(OnClash.STOP, RecordingWatch())


def test_the_preview_shows_both_paths(renaming: Renaming, batch: Path) -> None:
    preview = _preview(renaming, NameChange(title="Hike"))
    assert preview.path == BATCH
    assert preview.new_path == darkroom_path("2026/2026-10 Hike")
    assert preview.devices == ("Camera", "Phone")
    assert preview.needs_confirmation
    assert not preview.unchanged
    assert batch.is_dir()


def test_the_same_name_needs_no_confirmation_and_changes_nothing(
    renaming: Renaming, batch: Path
) -> None:
    change = NameChange(title="Walk")
    preview = _preview(renaming, change)
    assert preview.unchanged
    assert not preview.needs_confirmation
    report = _rename(renaming, change)
    assert (report.new_path, report.changed) == (BATCH, ())


def test_one_rename_covers_every_device(
    renaming: Renaming, batch: Path, areas: Areas
) -> None:
    report = _rename(renaming, NameChange(title="Hike"))
    new = areas.darkroom / "2026/2026-10 Hike"
    assert (new / "Camera" / "a.jpg").is_file()
    assert (new / "Phone" / "b.jpg").is_file()
    assert not batch.exists()
    assert report.new_path == darkroom_path("2026/2026-10 Hike")
    assert report.changed == (darkroom_path("2026"),)


def test_a_new_year_moves_the_batch_and_creates_the_year(
    renaming: Renaming, batch: Path, areas: Areas
) -> None:
    report = _rename(renaming, NameChange(date=BatchDate(2027, 1, 3)))
    assert (areas.darkroom / "2027/2027-01-03 Walk/Camera/a.jpg").is_file()
    assert report.changed == (
        darkroom_path("2026"),
        darkroom_path("2027"),
    )


@pytest.mark.parametrize("title", ["", "   "])
def test_a_blank_title_removes_the_title(
    renaming: Renaming, batch: Path, title: str
) -> None:
    preview = _preview(renaming, NameChange(title=title))
    assert preview.new_path == darkroom_path("2026/2026-10")


def test_changing_only_the_case_is_allowed(
    renaming: Renaming, batch: Path, areas: Areas
) -> None:
    report = _rename(renaming, NameChange(title="WALK"))
    assert [p.name for p in (areas.darkroom / "2026").iterdir()] == ["2026-10 WALK"]
    assert report.new_path.name == "2026-10 WALK"


def test_a_name_taken_ignoring_case_is_refused(
    renaming: Renaming, batch: Path, areas: Areas
) -> None:
    (areas.darkroom / "2026/2026-10 hike").mkdir()
    with pytest.raises(NameTaken) as taken:
        _preview(renaming, NameChange(title="Hike"))
    assert taken.value.taken_by == darkroom_path("2026/2026-10 hike")


def test_a_file_where_the_year_must_go_is_refused(
    renaming: Renaming, batch: Path, areas: Areas
) -> None:
    write(areas.darkroom / "2027")
    with pytest.raises(NameTaken):
        _preview(renaming, NameChange(date=BatchDate(2027, 1)))


def test_an_invalid_title_is_refused(renaming: Renaming, batch: Path) -> None:
    with pytest.raises(InvalidName):
        _preview(renaming, NameChange(title="no/slash"))


@pytest.mark.parametrize("path", ["2026", "2026/2026-10 Walk/Camera"])
def test_a_path_that_is_not_a_batch_is_refused(
    renaming: Renaming, batch: Path, path: str
) -> None:
    with pytest.raises(NotABatch):
        _preview(renaming, NameChange(title="x"), darkroom_path(path))


def test_a_missing_batch_is_refused(renaming: Renaming) -> None:
    with pytest.raises(NoSuchFolder):
        _preview(renaming, NameChange(title="Hike"))


def test_a_name_taken_since_the_preview_is_refused(
    renaming: Renaming, batch: Path, areas: Areas
) -> None:
    change = NameChange(title="Hike")
    _preview(renaming, change)
    (areas.darkroom / "2026/2026-10 Hike").mkdir()
    with pytest.raises(NameTaken):
        _preview(renaming, change)
    assert batch.is_dir()


def test_another_change_makes_another_plan(renaming: Renaming, batch: Path) -> None:
    agreed = _preview(renaming, NameChange(title="Hike")).fingerprint
    assert _preview(renaming, NameChange(title="Hike")).fingerprint == agreed
    assert _preview(renaming, NameChange(title="Trip")).fingerprint != agreed
    assert batch.is_dir()


def test_the_same_rename_in_another_darkroom_is_another_plan(
    batch: Path, areas: Areas, tmp_path: Path
) -> None:
    other = tmp_path / "other"
    (other / BATCH).mkdir(parents=True)
    change = NameChange(title="Hike")
    here = _preview(Renaming(Darkroom(areas.darkroom)), change)
    there = _preview(Renaming(Darkroom(other)), change)
    assert here.fingerprint != there.fingerprint


def test_progress_is_reported_before_the_folder_is_renamed(
    renaming: Renaming, batch: Path
) -> None:
    seen: list[bool] = []

    class Watch(RecordingWatch):
        def progress(self, done: int, total: int, current: Path | None) -> None:
            seen.append(batch.is_dir())

    planned = renaming.plan(Rename(BATCH, NameChange(title="Hike")))
    report = planned.do(OnClash.STOP, Watch())
    assert seen == [True]
    assert report.outcome is Outcome.DONE


def test_a_batch_typed_in_another_case_is_renamed_as_spelled_on_disk(
    renaming: Renaming, batch: Path, areas: Areas
) -> None:
    typed = darkroom_path("2026/2026-10 walk")
    preview = _preview(renaming, NameChange(title="Hike"), typed)
    assert preview.path.as_posix() == BATCH.as_posix()
    assert preview.new_path.as_posix() == "2026/2026-10 Hike"
    report = _rename(renaming, NameChange(title="Hike"), typed)
    assert report.path.as_posix() == BATCH.as_posix()
    assert [p.name for p in (areas.darkroom / "2026").iterdir()] == ["2026-10 Hike"]


@pytest.mark.parametrize("closed", [BATCH, BATCH.parent])
def test_a_batch_that_cannot_be_listed_is_not_renamed(
    renaming: Renaming,
    batch: Path,
    areas: Areas,
    unlistable: set[Path],
    closed: DarkroomPath,
) -> None:
    unlistable.add(areas.darkroom / closed)
    with pytest.raises(Unreadable, match="cannot be read: no permission"):
        _preview(renaming, NameChange(title="Hike"))
