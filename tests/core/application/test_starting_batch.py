"""Tests for starting a batch: devices, refusals and the folders created."""

from pathlib import Path

import pytest
from conftest import link_dir

from photo_darkroom_manager.core.application.starting_batch import StartingBatch
from photo_darkroom_manager.core.domain.batch import BatchDate, InvalidName
from photo_darkroom_manager.core.domain.darkroom import (
    Darkroom,
    LinkedOutside,
    NameTaken,
)
from photo_darkroom_manager.core.domain.darkroom_path import DARKROOM, darkroom_path
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint
from photo_darkroom_manager.core.domain.runs import PlanChanged, RunInProgress
from photo_darkroom_manager.core.filesystem.run_lock import RunLock

from .conftest import Areas, write

DATE = BatchDate(2026, 10)


@pytest.fixture
def starting(darkroom: Darkroom, run_lock: RunLock) -> StartingBatch:
    return StartingBatch(darkroom, run_lock)


@pytest.fixture
def camera(areas: Areas) -> Path:
    folder = areas.darkroom / "Camera" / "2026"
    folder.mkdir(parents=True)
    return folder.parent


def _start(starting: StartingBatch, device="Camera", date=DATE, title=None):
    preview = starting.prepare(device, date, title)
    return starting.run(device, date, title, preview.fingerprint)


def test_an_existing_device_needs_no_confirmation(
    starting: StartingBatch, camera: Path
) -> None:
    preview = starting.prepare("Camera", DATE, "Walk")
    assert preview.path == darkroom_path("Camera/2026/2026-10 Walk")
    assert not preview.new_device
    assert not preview.needs_confirmation


def test_a_device_named_ignoring_case_is_that_device(
    starting: StartingBatch, camera: Path
) -> None:
    preview = starting.prepare(" camera ", DATE)
    assert preview.path == darkroom_path("Camera/2026/2026-10")
    assert preview.batch.device == "Camera"
    assert not preview.new_device


def test_a_new_device_needs_confirmation(starting: StartingBatch, areas: Areas) -> None:
    preview = starting.prepare("Drone", DATE)
    assert preview.new_device
    assert preview.needs_confirmation
    assert list(areas.darkroom.iterdir()) == []


def test_the_run_creates_the_batch_and_publish(
    starting: StartingBatch, camera: Path, areas: Areas
) -> None:
    report = _start(starting, title="Walk")
    batch = areas.darkroom / "Camera/2026/2026-10 Walk"
    assert (batch / "PUBLISH").is_dir()
    assert not (batch / "PHOTOS").exists()
    assert report.path == darkroom_path("Camera/2026/2026-10 Walk")
    assert report.changed == (darkroom_path("Camera/2026"),)


def test_a_new_year_changes_the_device(
    starting: StartingBatch, camera: Path, areas: Areas
) -> None:
    report = _start(starting, date=BatchDate(2027, 1, 3))
    assert (areas.darkroom / "Camera/2027/2027-01-03/PUBLISH").is_dir()
    assert report.changed == (darkroom_path("Camera"),)


def test_a_new_device_changes_the_darkroom(
    starting: StartingBatch, areas: Areas
) -> None:
    report = _start(starting, device="Drone")
    assert (areas.darkroom / "Drone/2026/2026-10/PUBLISH").is_dir()
    assert report.changed == (DARKROOM,)


def test_a_taken_batch_name_is_refused_ignoring_case(
    starting: StartingBatch, camera: Path
) -> None:
    (camera / "2026" / "2026-10 walk").mkdir()
    with pytest.raises(NameTaken) as taken:
        starting.prepare("Camera", DATE, "Walk")
    assert taken.value.taken_by == darkroom_path("Camera/2026/2026-10 walk")


def test_a_file_where_the_year_must_go_is_refused(
    starting: StartingBatch, camera: Path
) -> None:
    write(camera / "2027", "keep")
    with pytest.raises(NameTaken) as taken:
        starting.prepare("Camera", BatchDate(2027, 1))
    assert taken.value.path == darkroom_path("Camera/2027")


def test_a_file_where_the_device_must_go_is_refused(
    starting: StartingBatch, areas: Areas
) -> None:
    write(areas.darkroom / "Drone", "keep")
    with pytest.raises(NameTaken):
        starting.prepare("drone", DATE)


@pytest.mark.parametrize("device", ["", "a/b", "..", "PUBLISH", "photos", "CON"])
def test_an_invalid_device_is_refused(
    starting: StartingBatch, areas: Areas, device: str
) -> None:
    with pytest.raises(InvalidName):
        starting.prepare(device, DATE)
    assert list(areas.darkroom.iterdir()) == []


def test_a_batch_made_since_the_preview_is_refused(
    starting: StartingBatch, camera: Path
) -> None:
    preview = starting.prepare("Camera", DATE)
    write(camera / "2026" / "2026-10" / "a.jpg")
    with pytest.raises(NameTaken):
        starting.run("Camera", DATE, None, preview.fingerprint)
    assert (camera / "2026" / "2026-10" / "a.jpg").is_file()


def test_a_device_made_since_the_preview_is_refused(
    starting: StartingBatch, areas: Areas
) -> None:
    preview = starting.prepare("Drone", DATE)
    (areas.darkroom / "Drone").mkdir()
    with pytest.raises(PlanChanged):
        starting.run("Drone", DATE, None, preview.fingerprint)


def test_a_made_up_fingerprint_is_refused(
    starting: StartingBatch, camera: Path, areas: Areas
) -> None:
    with pytest.raises(PlanChanged):
        starting.run("Camera", DATE, None, Fingerprint("000000000000"))
    assert not (camera / "2026" / "2026-10").exists()


def test_a_second_run_at_once_is_refused(
    starting: StartingBatch, camera: Path, run_lock: RunLock
) -> None:
    preview = starting.prepare("Camera", DATE)
    with run_lock.held("archive"), pytest.raises(RunInProgress):
        starting.run("Camera", DATE, None, preview.fingerprint)
    assert not (camera / "2026" / "2026-10").exists()


def test_a_device_linked_outside_the_darkroom_is_refused(
    starting: StartingBatch, areas: Areas, tmp_path: Path
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    link_dir(areas.darkroom / "Camera", outside)
    with pytest.raises(LinkedOutside, match="leads out of the darkroom"):
        starting.prepare("Camera", DATE)
    assert list(outside.iterdir()) == []


def test_a_device_linked_outside_after_the_preview_is_refused(
    starting: StartingBatch, camera: Path, areas: Areas, tmp_path: Path
) -> None:
    preview = starting.prepare("Camera", DATE)
    outside = tmp_path / "outside"
    outside.mkdir()
    (camera / "2026").rmdir()
    camera.rmdir()
    link_dir(areas.darkroom / "Camera", outside)
    with pytest.raises(LinkedOutside):
        starting.run("Camera", DATE, None, preview.fingerprint)
    assert list(outside.iterdir()) == []
