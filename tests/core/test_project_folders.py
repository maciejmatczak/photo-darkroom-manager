"""A batch with a folder that is none of the user's devices, like a video
project: every action on the batch, on the folder, and on a device beside it."""

import stat
from collections.abc import Callable
from pathlib import Path

import pytest

from photo_darkroom_manager.core import (
    Core,
    DarkroomPath,
    Settings,
    SettingsNotWritten,
    SettingsUnreadable,
    SettingUp,
    StopOrSkip,
    build_core,
    open_setup,
)
from photo_darkroom_manager.core.domain.batch import BatchDate, InvalidName
from photo_darkroom_manager.core.domain.command_template import CommandTemplate
from photo_darkroom_manager.core.domain.darkroom import NotADeviceFolder
from photo_darkroom_manager.core.domain.darkroom_path import darkroom_path
from photo_darkroom_manager.core.domain.device_names import DeviceNames
from photo_darkroom_manager.core.domain.folder_view import Action, FolderKind

from .conftest import RecordingWatch

WALK = darkroom_path("2026/2026-10 Walk")
CAMERA = darkroom_path(f"{WALK}/Camera")
RESOLVE = darkroom_path(f"{WALK}/Resolve")

FILES = (
    "Camera/a.jpg",
    "Camera/PUBLISH/best.jpg",
    "Resolve/clip.mp4",
    "Resolve/still.jpg",
    "Resolve/Cache/c1/frame.jpg",
    "Resolve/PUBLISH/film.mp4",
    "Resolve/project.drp",
)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    folders = [tmp_path / name for name in ("darkroom", "showroom", "archive")]
    for folder in folders:
        folder.mkdir()
    for name in FILES:
        file = folders[0] / WALK / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(name)
    return Settings(
        *folders,
        cull_command=CommandTemplate('cull "{folder}"'),
        edit_command=CommandTemplate('edit "{folder}"'),
        devices=DeviceNames("camera, Phone"),
    )


@pytest.fixture
def setup(settings: Settings, tmp_path: Path) -> SettingUp:
    """The settings stored, as the app has them."""
    setup = open_setup(tmp_path / "config", tmp_path / "data")
    setup.store(settings)
    return setup


@pytest.fixture
def core(settings: Settings, setup: SettingUp, tmp_path: Path) -> Core:
    return build_core(settings, setup, tmp_path / "logs", tmp_path / "data")


def _below(folder: Path) -> dict[str, str]:
    return {
        p.relative_to(folder).as_posix(): p.read_text()
        for p in folder.rglob("*")
        if p.is_file()
    }


def _agree(use_case, path: DarkroomPath):
    agreed = use_case.prepare(path).fingerprint
    return use_case.run(path, agreed, StopOrSkip.STOP, RecordingWatch())


def test_it_is_one_entry_that_counts_all_it_holds(core: Core) -> None:
    batch = core.overview.folder(WALK)
    camera, resolve = batch.children
    assert (camera.kind, resolve.kind) == (FolderKind.DEVICE, FolderKind.PROJECT)
    assert resolve.total is not None and batch.total is not None
    assert (resolve.total.photos, resolve.total.videos) == (2, 2)
    assert (resolve.total.files, resolve.children) == (5, ())
    assert batch.total.files == 6  # all but the device's PUBLISH
    assert (resolve.untidy_total, batch.untidy_total) == (0, 1)
    assert core.overview.actions(resolve) == {Action.OPEN, Action.ARCHIVE}


def test_tidying_and_publishing_the_batch_pass_it_by(
    core: Core, settings: Settings
) -> None:
    before = _below(settings.darkroom / RESOLVE)

    assert _agree(core.tidying, WALK).left_alone == ()
    published = _agree(core.publishing, WALK)

    assert (published.published, published.left_alone) == (1, ())
    assert _below(settings.darkroom / RESOLVE) == before
    assert (settings.darkroom / CAMERA / "PHOTOS" / "a.jpg").is_file()


@pytest.mark.parametrize("below", ["", "/Cache", "/PUBLISH"])
@pytest.mark.parametrize(
    "ask",
    [
        lambda core, path: core.tidying.prepare(path),
        lambda core, path: core.publishing.prepare(path),
        lambda core, path: core.opening.for_culling(path),
        lambda core, path: core.opening.for_editing(path),
    ],
    ids=["tidy", "publish", "cull", "edit"],
)
def test_no_work_is_done_in_it(
    core: Core, ask: Callable[[Core, DarkroomPath], object], below: str
) -> None:
    with pytest.raises(NotADeviceFolder, match="Resolve is not one of your devices"):
        ask(core, darkroom_path(f"{RESOLVE}{below}"))


def test_it_is_archived_with_the_batch(core: Core, settings: Settings) -> None:
    before = _below(settings.darkroom)
    preview = core.archiving.prepare(WALK)
    assert (preview.devices, preview.project_folders) == (("Camera",), ("Resolve",))
    assert (preview.from_publish, preview.left_alone) == (1, ())

    _agree(core.archiving, WALK)

    assert _below(settings.archive) == before
    assert list(settings.darkroom.iterdir()) == []


def test_it_is_archived_on_its_own(core: Core, settings: Settings) -> None:
    before = _below(settings.darkroom / RESOLVE)
    preview = core.archiving.prepare(RESOLVE)
    assert (preview.devices, preview.project_folders) == ((), ("Resolve",))

    _agree(core.archiving, RESOLVE)

    assert _below(settings.archive / RESOLVE) == before
    assert not (settings.darkroom / RESOLVE).exists()
    assert (settings.darkroom / CAMERA / "a.jpg").is_file()


def test_it_stays_when_the_last_device_is_archived(
    core: Core, settings: Settings
) -> None:
    before = _below(settings.darkroom / RESOLVE)
    _agree(core.archiving, CAMERA)
    assert not (settings.darkroom / CAMERA).exists()
    assert _below(settings.darkroom / RESOLVE) == before


def test_without_named_devices_every_folder_is_a_devices(
    settings: Settings, tmp_path: Path
) -> None:
    for devices in (None, DeviceNames(" , ")):
        plain = Settings(
            settings.darkroom, settings.showroom, settings.archive, devices=devices
        )
        core = build_core(
            plain,
            open_setup(tmp_path / "config", tmp_path / "data"),
            tmp_path / "logs",
            tmp_path / "data",
        )
        kinds = {c.kind for c in core.overview.folder(WALK).children}
        assert kinds == {FolderKind.DEVICE}


DATE = BatchDate(2026, 11)


def test_a_named_device_is_known_before_its_first_batch(core: Core) -> None:
    preview = core.starting_batch.prepare(["phone"], DATE)
    assert (preview.devices, preview.new_devices) == (("Phone",), ())
    assert not preview.needs_confirmation


def test_a_new_device_must_join_the_named_ones(core: Core) -> None:
    preview = core.starting_batch.prepare(["Camera", "Drone"], DATE)
    assert preview.new_devices == preview.joins_settings == ("Drone",)
    assert preview.needs_confirmation
    report = core.starting_batch.run(
        ["Camera", "Drone"], DATE, None, preview.fingerprint
    )
    assert report.joins_settings == ("Drone",)


def test_a_project_folder_named_as_a_new_device_becomes_its_folder(
    core: Core, settings: Settings
) -> None:
    preview = core.starting_batch.prepare(["resolve"], BatchDate(2026, 10), "Walk")
    assert preview.adds == preview.joins_settings == ("Resolve",)
    core.starting_batch.run(
        ["resolve"], BatchDate(2026, 10), "Walk", preview.fingerprint
    )
    names = {p.name for p in (settings.darkroom / WALK).iterdir()}
    assert names == {"Camera", "Resolve"}


def test_a_device_that_cannot_be_kept_in_the_settings_is_refused(core: Core) -> None:
    with pytest.raises(InvalidName, match="comma"):
        core.starting_batch.prepare(["Drone, big"], DATE)


@pytest.mark.parametrize("fault", ["read only", "garbled"])
def test_a_settings_file_that_cannot_keep_the_device_stops_the_batch(
    core: Core, settings: Settings, tmp_path: Path, fault: str
) -> None:
    file = tmp_path / "config" / "config.yaml"
    preview = core.starting_batch.prepare(["Drone"], DATE)
    if fault == "garbled":
        file.write_text("devices: [")
    else:
        file.chmod(stat.S_IREAD)
    content = file.read_bytes()
    before = _below(settings.darkroom)
    refusal = SettingsUnreadable if fault == "garbled" else SettingsNotWritten
    try:
        with pytest.raises(refusal):
            core.starting_batch.run(["Drone"], DATE, None, preview.fingerprint)
    finally:
        file.chmod(stat.S_IREAD | stat.S_IWRITE)

    assert file.read_bytes() == content
    assert _below(settings.darkroom) == before
    assert not (settings.darkroom / "2026" / "2026-11").exists()
