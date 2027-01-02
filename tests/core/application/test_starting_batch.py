"""Tests for starting a batch: devices, refusals and the folders created."""

from contextlib import contextmanager
from pathlib import Path

import pytest
from conftest import link_dir

from photo_darkroom_manager.core.application.starting_batch import (
    NewBatchReport,
    NoMainDevice,
    StartingBatch,
)
from photo_darkroom_manager.core.domain.batch import BatchDate, InvalidName
from photo_darkroom_manager.core.domain.darkroom import (
    Darkroom,
    LinkedOutside,
    NameTaken,
    NoSuchFolder,
    NotABatch,
)
from photo_darkroom_manager.core.domain.darkroom_path import DARKROOM, darkroom_path
from photo_darkroom_manager.core.domain.device_names import DeviceNames
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint
from photo_darkroom_manager.core.domain.runs import PlanChanged, RunInProgress
from photo_darkroom_manager.core.domain.settings import Settings, SettingsNotWritten
from photo_darkroom_manager.core.filesystem import folders
from photo_darkroom_manager.core.filesystem.run_lock import LockHeld, RunLock
from photo_darkroom_manager.core.ports.settings_store import (
    FILE,
    SettingsUnreadable,
)

from .conftest import Areas, FakeStore, every_file, write

DATE = BatchDate(2026, 10)


@pytest.fixture
def starting(darkroom: Darkroom, run_lock: RunLock) -> StartingBatch:
    return StartingBatch(darkroom, FakeStore(), run_lock)


@pytest.fixture
def lake(areas: Areas) -> Path:
    """Another batch, with Camera and Phone: the devices that are known."""
    folder = areas.darkroom / "2026" / "2026-09 Lake"
    (folder / "Camera").mkdir(parents=True)
    (folder / "Phone").mkdir()
    return folder


def _start(
    starting: StartingBatch,
    *devices: str,
    date: BatchDate = DATE,
    title: str | None = None,
) -> NewBatchReport:
    preview = starting.prepare(devices, date, title)
    return starting.run(devices, date, title, preview.fingerprint)


def test_a_new_batch_for_known_devices_needs_no_confirmation(
    starting: StartingBatch, lake: Path
) -> None:
    preview = starting.prepare(["Camera", "Phone"], DATE, "Walk")
    assert preview.path == darkroom_path("2026/2026-10 Walk")
    assert preview.new_batch
    assert preview.adds == preview.devices == ("Camera", "Phone")
    assert preview.new_devices == ()
    assert not preview.needs_confirmation


def test_a_device_named_ignoring_case_is_that_device(
    starting: StartingBatch, lake: Path
) -> None:
    preview = starting.prepare([" camera ", "CAMERA"], DATE)
    assert preview.devices == ("Camera",)
    assert preview.new_devices == ()


def test_a_new_device_needs_confirmation(
    starting: StartingBatch, lake: Path, areas: Areas
) -> None:
    preview = starting.prepare(["Camera", "Drone"], DATE)
    assert preview.new_devices == ("Drone",)
    assert preview.needs_confirmation
    assert not (areas.darkroom / "2026" / "2026-10").exists()


def test_the_run_gives_every_device_a_folder_and_publish(
    starting: StartingBatch, lake: Path, areas: Areas
) -> None:
    report = _start(starting, "Camera", "Phone", title="Walk")
    batch = areas.darkroom / "2026/2026-10 Walk"
    assert sorted(p.relative_to(batch).as_posix() for p in batch.rglob("*")) == [
        "Camera",
        "Camera/PUBLISH",
        "Phone",
        "Phone/PUBLISH",
    ]
    assert report.path == darkroom_path("2026/2026-10 Walk")
    assert (report.new_batch, report.added) == (True, ("Camera", "Phone"))
    assert report.changed == (darkroom_path("2026"),)


def test_a_new_year_changes_the_darkroom(
    starting: StartingBatch, lake: Path, areas: Areas
) -> None:
    report = _start(starting, "Camera", date=BatchDate(2027, 1, 3))
    assert (areas.darkroom / "2027/2027-01-03/Camera/PUBLISH").is_dir()
    assert report.changed == (DARKROOM,)


def test_a_batch_that_exists_gets_the_device_it_lacks(
    starting: StartingBatch, lake: Path
) -> None:
    write(lake / "Camera" / "a.jpg", "mine")
    (lake / "Camera" / "PUBLISH").mkdir()
    date = BatchDate(2026, 9)
    preview = starting.prepare(["camera", "Drone"], date, "lake")
    assert preview.path.as_posix() == "2026/2026-09 Lake"
    assert not preview.new_batch
    assert (preview.devices, preview.adds) == (("Camera", "Drone"), ("Drone",))
    assert preview.needs_confirmation

    report = _start(starting, "camera", "Drone", date=date, title="lake")

    assert (report.new_batch, report.added) == (False, ("Drone",))
    assert report.changed == (darkroom_path("2026/2026-09 Lake"),)
    assert (lake / "Drone" / "PUBLISH").is_dir()
    assert (lake / "Camera" / "a.jpg").read_text() == "mine"


def test_adding_a_known_device_to_a_batch_is_confirmed_too(
    starting: StartingBatch, lake: Path, areas: Areas
) -> None:
    (areas.darkroom / "2026" / "2026-10" / "Camera").mkdir(parents=True)
    preview = starting.prepare(["Phone"], DATE)
    assert preview.new_devices == ()
    assert preview.needs_confirmation


def test_a_batch_with_every_device_is_left_as_it_is(
    starting: StartingBatch, lake: Path
) -> None:
    date = BatchDate(2026, 9)
    preview = starting.prepare(["Camera"], date, "Lake")
    assert preview.unchanged
    assert not preview.needs_confirmation
    report = _start(starting, "Camera", date=date, title="Lake")
    assert (report.new_batch, report.added, report.changed) == (False, (), ())
    assert list((lake / "Camera").iterdir()) == []


@pytest.mark.parametrize(
    "taken", ["2027", "2027/2027-01 Walk", "2027/2027-01 Walk/camera"]
)
def test_a_file_where_a_folder_must_go_is_refused(
    starting: StartingBatch, areas: Areas, taken: str
) -> None:
    write(areas.darkroom / taken, "keep")
    with pytest.raises(NameTaken) as refusal:
        starting.prepare(["Camera"], BatchDate(2027, 1), "Walk")
    assert refusal.value.taken_by == darkroom_path(taken)
    assert (areas.darkroom / taken).read_text() == "keep"


@pytest.mark.parametrize("device", ["", "a/b", "..", "PUBLISH", "photos", "CON"])
def test_an_invalid_device_is_refused(
    starting: StartingBatch, areas: Areas, device: str
) -> None:
    with pytest.raises(InvalidName) as refusal:
        starting.prepare(["Camera", device], DATE)
    assert refusal.value.part == "device"
    assert list(areas.darkroom.iterdir()) == []


def test_a_batch_without_a_device_is_refused(starting: StartingBatch) -> None:
    with pytest.raises(InvalidName, match="at least one device"):
        starting.prepare([], DATE)


@pytest.mark.parametrize(
    "made", ["2026/2026-10/Phone", "2026/2026-10", "2025/2025-01/Drone"]
)
def test_folders_made_since_the_preview_are_noticed(
    starting: StartingBatch, areas: Areas, made: str
) -> None:
    preview = starting.prepare(["Drone"], DATE)
    (areas.darkroom / made).mkdir(parents=True)
    with pytest.raises(PlanChanged):
        starting.run(["Drone"], DATE, None, preview.fingerprint)
    assert not (areas.darkroom / "2026" / "2026-10" / "Drone").exists()


def test_a_made_up_fingerprint_is_refused(
    starting: StartingBatch, areas: Areas
) -> None:
    with pytest.raises(PlanChanged):
        starting.run(["Camera"], DATE, None, Fingerprint("000000000000"))
    assert list(areas.darkroom.iterdir()) == []


def test_a_second_run_at_once_is_refused(
    starting: StartingBatch, areas: Areas, run_lock: RunLock
) -> None:
    preview = starting.prepare(["Camera"], DATE)
    with run_lock.held("archive"), pytest.raises(RunInProgress):
        starting.run(["Camera"], DATE, None, preview.fingerprint)
    assert list(areas.darkroom.iterdir()) == []


@pytest.mark.parametrize("link", ["2026", "2026/2026-10", "2026/2026-10/Camera"])
def test_a_folder_linked_outside_the_darkroom_is_refused(
    starting: StartingBatch, areas: Areas, tmp_path: Path, link: str
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (areas.darkroom / link).parent.mkdir(parents=True, exist_ok=True)
    link_dir(areas.darkroom / link, outside)
    with pytest.raises(LinkedOutside, match="leads out of the darkroom"):
        starting.prepare(["Camera"], DATE)
    assert list(outside.iterdir()) == []


def test_a_year_linked_outside_after_the_preview_is_refused(
    starting: StartingBatch, areas: Areas, tmp_path: Path
) -> None:
    preview = starting.prepare(["Camera"], DATE)
    outside = tmp_path / "outside"
    outside.mkdir()
    link_dir(areas.darkroom / "2026", outside)
    with pytest.raises(LinkedOutside):
        starting.run(["Camera"], DATE, None, preview.fingerprint)
    assert list(outside.iterdir()) == []


def test_the_known_devices_are_the_named_ones_else_those_found(
    areas: Areas, run_lock: RunLock, lake: Path
) -> None:
    (areas.darkroom / "2027" / "2027-09" / "phone").mkdir(parents=True)
    found = StartingBatch(
        Darkroom(areas.darkroom), FakeStore(), run_lock
    ).known_devices()
    assert (found.names, found.main) == (("Camera", "phone"), None)

    named = Darkroom(areas.darkroom, ["Phone", "Drone"])
    known = StartingBatch(named, FakeStore(), run_lock).known_devices()
    assert (known.names, known.main) == (("Phone", "Drone"), "Phone")


def test_a_batch_named_by_its_path_gets_devices(
    starting: StartingBatch, areas: Areas
) -> None:
    write(areas.darkroom / "2026" / "2026-10 Walk" / "Camera" / "a.jpg")
    path = darkroom_path("2026/2026-10 walk")
    preview = starting.prepare_adding(path, ["Phone", "camera"])
    assert preview.path.as_posix() == "2026/2026-10 Walk"
    assert (preview.new_batch, preview.adds) == (False, ("Phone",))

    with pytest.raises(PlanChanged):
        starting.run_adding(path, ["Drone"], preview.fingerprint)
    report = starting.run_adding(path, ["Phone", "camera"], preview.fingerprint)

    assert (report.added, report.changed) == (("Phone",), (preview.path,))
    assert (areas.darkroom / preview.path / "Phone" / "PUBLISH").is_dir()


@pytest.mark.parametrize(
    ("path", "refusal"),
    [
        ("2026", NotABatch),
        ("2026/2026-10 Walk/Camera", NotABatch),
        ("2026/2026-12 Gone", NoSuchFolder),
    ],
)
def test_devices_are_added_only_to_a_batch_that_is_there(
    starting: StartingBatch, path: str, refusal: type[Exception]
) -> None:
    with pytest.raises(refusal):
        starting.prepare_adding(darkroom_path(path), ["Camera"])


def _named(areas: Areas, *names: str) -> StartingBatch:
    darkroom = Darkroom(areas.darkroom, names)
    return StartingBatch(darkroom, FakeStore(), RunLock(areas.darkroom.parent / "data"))


def test_no_device_named_means_the_main_one(areas: Areas) -> None:
    starting = _named(areas, "Phone", "Camera")
    preview = starting.prepare(None, DATE, "Walk")
    assert preview.devices == ("Phone",)
    report = starting.run(None, DATE, "Walk", preview.fingerprint)
    assert report.added == ("Phone",)
    batch = areas.darkroom / "2026" / "2026-10 Walk"
    assert [p.name for p in batch.iterdir()] == ["Phone"]


def test_an_empty_list_of_devices_is_not_the_main_one(areas: Areas) -> None:
    starting = _named(areas, "Phone")
    with pytest.raises(InvalidName, match="choose at least one device"):
        starting.prepare([], DATE)
    with pytest.raises(InvalidName, match="choose at least one device"):
        starting.run((), DATE, None, Fingerprint("000000000000"))
    assert list(areas.darkroom.iterdir()) == []


def test_without_a_main_device_none_must_be_named(
    starting: StartingBatch, areas: Areas, lake: Path
) -> None:
    with pytest.raises(NoMainDevice):
        starting.prepare(None, DATE)
    with pytest.raises(NoMainDevice):
        starting.run(None, DATE, None, Fingerprint("000000000000"))
    assert [p.name for p in (areas.darkroom / "2026").iterdir()] == [lake.name]


def _stored(areas: Areas, devices: str | None = "Camera") -> FakeStore:
    names = None if devices is None else DeviceNames(devices)
    return FakeStore(
        Settings(areas.darkroom, areas.showroom, areas.archive, devices=names)
    )


def _joining(areas: Areas, store: FakeStore) -> StartingBatch:
    """Starts batches for a user who names ``Camera``."""
    darkroom = Darkroom(areas.darkroom, ("Camera",))
    return StartingBatch(darkroom, store, RunLock(areas.app))


def _join(starting: StartingBatch, *devices: str) -> NewBatchReport:
    preview = starting.prepare(devices, DATE, "Walk")
    return starting.run(devices, DATE, "Walk", preview.fingerprint)


def test_a_new_device_is_stored_in_the_run_s_turn_before_any_folder(
    areas: Areas,
) -> None:
    turns: list[str] = []
    seen: list[tuple[bool, list[Path]]] = []

    class Counting(RunLock):
        @contextmanager
        def held(self, action: str):
            turns.append(action)
            with super().held(action):
                yield

    class Watched(FakeStore):
        def save(self, settings: Settings) -> None:
            held = False
            try:
                with RunLock(areas.app).held("other"):
                    pass
            except LockHeld:
                held = True
            seen.append((held, list(areas.darkroom.iterdir())))
            super().save(settings)

    store = Watched(_stored(areas).settings)
    starting = _joining(areas, store)
    starting.run_lock = Counting(areas.app)

    report = _join(starting, "Drone")

    assert turns == ["new_batch"]
    assert seen == [(True, [])]
    assert store.settings is not None
    assert store.settings.devices == DeviceNames("Camera, Drone")
    assert report.joins_settings == ("Drone",)
    assert report.changed == (DARKROOM,)


def test_a_known_device_leaves_the_settings_alone(areas: Areas) -> None:
    store = _stored(areas)
    report = _join(_joining(areas, store), "camera")
    assert report.added == ("Camera",)
    assert store.saved == []


@pytest.mark.parametrize("devices", [None, ","])
def test_nothing_is_stored_when_the_stored_settings_name_no_device(
    areas: Areas, devices: str | None
) -> None:
    store = _stored(areas, devices)
    _join(_joining(areas, store), "Drone")
    assert store.saved == []


def test_a_change_of_the_stored_settings_by_someone_else_is_kept(
    areas: Areas,
) -> None:
    store = _stored(areas)
    starting = _joining(areas, store)
    preview = starting.prepare(["Drone"], DATE)
    store.settings = _stored(areas, "Camera, Tablet").settings

    starting.run(["Drone"], DATE, None, preview.fingerprint)

    assert store.settings is not None
    assert store.settings.devices == DeviceNames("Camera, Tablet, Drone")


def test_a_device_added_to_a_batch_is_stored(areas: Areas) -> None:
    (areas.darkroom / "2026" / "2026-10 Walk" / "Camera").mkdir(parents=True)
    store = _stored(areas)
    starting = _joining(areas, store)
    path = darkroom_path("2026/2026-10 Walk")
    preview = starting.prepare_adding(path, ["Drone"])

    report = starting.run_adding(path, ["Drone"], preview.fingerprint)

    assert store.settings is not None
    assert store.settings.devices == DeviceNames("Camera, Drone")
    assert report.changed == (DARKROOM,)


def test_while_another_run_goes_on_no_device_is_stored(areas: Areas) -> None:
    store = _stored(areas)
    starting = _joining(areas, store)
    preview = starting.prepare(["Drone"], DATE)
    with RunLock(areas.app).held("tidy"), pytest.raises(RunInProgress):
        starting.run(["Drone"], DATE, None, preview.fingerprint)
    assert store.saved == []
    assert list(areas.darkroom.iterdir()) == []


class _ReadOnly(FakeStore):
    def save(self, settings: Settings) -> None:
        raise PermissionError(13, "the file is read-only")


class _Garbled(FakeStore):
    def load(self) -> Settings | None:
        raise SettingsUnreadable({FILE: "not YAML"})


@pytest.mark.parametrize(
    ("kind", "refusal"),
    [(_ReadOnly, SettingsNotWritten), (_Garbled, SettingsUnreadable)],
)
def test_settings_that_cannot_keep_a_device_stop_it_before_any_folder(
    areas: Areas, kind: type[FakeStore], refusal: type[Exception]
) -> None:
    store = kind(_stored(areas).settings)
    before = every_file(areas)
    with pytest.raises(refusal):
        _join(_joining(areas, store), "Drone")
    assert every_file(areas) == before


def test_a_folder_that_cannot_be_made_leaves_the_device_stored(
    areas: Areas, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(folder: Path) -> None:
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(folders, "create", refuse)
    store = _stored(areas)
    with pytest.raises(PermissionError):
        _join(_joining(areas, store), "Drone")
    assert store.settings is not None
    assert store.settings.devices == DeviceNames("Camera, Drone")
