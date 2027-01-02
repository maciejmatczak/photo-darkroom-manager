"""Whole workflows through the front door, on real folders.

Each test builds a core over a temporary darkroom, showroom and archive and
asks it the way a client does: preview a change, then carry out as a job what
the preview's fingerprint names. They cover what spans several use cases: the
same batch published and archived under each device, a rename that leaves
the other areas alone, and a tidy that keeps ``PUBLISH``.
"""

import os
import unicodedata
from dataclasses import replace
from pathlib import Path
from typing import Literal

import pytest

from core.conftest import carry_out
from photo_darkroom_manager.core import (
    AddDevices,
    Archive,
    ArchiveReport,
    BatchDate,
    Change,
    Core,
    Counts,
    DarkroomPath,
    DeviceNames,
    Fingerprint,
    JobOutcome,
    NameChange,
    NewBatch,
    OnClash,
    PlanChanged,
    Publish,
    Rename,
    RunInProgress,
    Settings,
    Tidy,
    darkroom_path,
    open_core,
)
from photo_darkroom_manager.core.adapters.yaml_settings_store import (
    YamlSettingsStore,
)
from photo_darkroom_manager.core.compose.services import build_services
from photo_darkroom_manager.core.domain.runs import RunWatch
from photo_darkroom_manager.core.filesystem.run_lock import RunLock


@pytest.fixture
def areas(tmp_path: Path) -> Settings:
    folders = [tmp_path / name for name in ("darkroom", "showroom", "archive")]
    for folder in folders:
        folder.mkdir()
    darkroom, showroom, archive = folders
    return Settings(darkroom, showroom, archive)


@pytest.fixture
def core(areas: Settings, tmp_path: Path) -> Core:
    core = open_core(tmp_path / "config", tmp_path / "data", tmp_path / "logs")
    core.settings.store(areas)
    return core


def _new_batch(
    core: Core, device: str, date: BatchDate, title: str | None = None
) -> DarkroomPath:
    """Start the batch for *device*; return the device's folder."""
    change = NewBatch((device,), date, title)
    return carry_out(core, change).path / device


def _tidy(core: Core, path):
    return carry_out(core, Tidy(path))


def _publish(core: Core, path):
    return carry_out(core, Publish(path))


def _archive(core: Core, path) -> ArchiveReport:
    return carry_out(core, Archive(path))


def _tidy_watched(areas: Settings, path, watch: RunWatch):
    """A tidy that *watch* follows itself, to stop after a certain file."""
    store = YamlSettingsStore(areas.darkroom.parent / "config")
    services = build_services(areas, store, areas.darkroom.parent / "logs")
    planned = services.planner(Tidy(path), lambda: False)
    return planned.do(OnClash.STOP, watch)


def test_a_new_batch_is_seen_from_the_darkroom_down(core: Core, areas: Settings):
    assert core.darkroom.read().children == ()
    path = _new_batch(core, "Camera", BatchDate(2026, 10))
    assert path == darkroom_path("2026/2026-10/Camera")
    (areas.darkroom / path / "loose.jpg").write_bytes(b"image")
    view = core.darkroom.read()
    (year,) = view.children
    (batch,) = year.children
    (device,) = batch.children
    assert [v.path for v in (year, batch, device)] == [
        darkroom_path("2026"),
        darkroom_path("2026/2026-10"),
        path,
    ]
    one_photo = Counts(photos=1, files=1)
    assert all(v.total == one_photo for v in (view, year, batch, device))
    assert all(v.untidy_total == 1 for v in (view, year, batch, device))


def test_the_untidy_count_is_what_tidy_would_move_or_clash(core: Core, areas: Settings):
    batch = _new_batch(core, "Camera", BatchDate(2026, 10), "Walk")
    folder = areas.darkroom / batch
    for name in (
        "loose.jpg",
        "shot.jpg",
        "shot.xmp",
        "VIDEOS/wrong.jpg",
        "sub/a.jpg",
        "sub/b.mp4",
        "sub/deeper/c.jpg",
        "taken.jpg",
        "PHOTOS/taken.jpg",
        "twice.jpg",
        "VIDEOS/twice.jpg",
        "live.heic",
        "live.mov",
        "loose.raf",
        "loose.xmp",
        "shot.raf.dop",
        "orphan.xmp",
        "PUBLISH/edit.jpg",
        "PUBLISH/sub/edit.jpg",
        "sub/PUBLISH/edit.jpg",
        "PHOTOS/deep/d.jpg",
        "notes.txt",
    ):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(name.encode())

    views = [core.darkroom.read(batch)]
    for view in views:
        views.extend(view.children)
    for view in views:
        preview = core.preview(Tidy(view.path))
        waiting = preview.photos + preview.videos + len(preview.clashes)
        assert view.untidy_total == waiting, view.path
    # live.heic and live.mov are two; shot and loose are one each.
    assert views[0].untidy_total == 12


def test_devices_share_an_album_and_archive_apart(core: Core, areas: Settings):
    album = areas.showroom / "2026" / "2026-10 Walk"
    for device in ("Camera", "Phone"):
        batch = _new_batch(core, device, BatchDate(2026, 10), "Walk")
        folder = areas.darkroom / batch
        (folder / "PUBLISH" / f"{device}.jpg").write_bytes(device.encode())
        (folder / "PHOTOS" / "nested").mkdir(parents=True)
        (folder / "PHOTOS" / "nested" / "original.raw").write_bytes(b"raw")

        assert core.preview(Publish(batch)).showroom_path == album
        _publish(core, batch)

        nested = batch / "PHOTOS" / "nested"
        kept = areas.archive / "2026" / "2026-10 Walk" / device / "PHOTOS" / "nested"
        assert core.preview(Archive(nested)).archive_path == kept
        _archive(core, nested)
        assert (kept / "original.raw").read_bytes() == b"raw"
    assert sorted(p.name for p in album.iterdir()) == ["Camera.jpg", "Phone.jpg"]


@pytest.mark.parametrize("form", ["NFC", "NFD"])
def test_a_batch_with_polish_letters_is_published_and_archived(
    core: Core, areas: Settings, form: Literal["NFC", "NFD"]
):
    name = unicodedata.normalize(form, "2026-10 Zażółć gęślą jaźń")
    path = darkroom_path(f"2026/{name}/Camera")
    batch = areas.darkroom / path
    (batch / "PUBLISH").mkdir(parents=True)
    (batch / "PUBLISH" / "a.jpg").write_bytes(b"a")
    (batch / "b.jpg").write_bytes(b"b")

    _publish(core, path)
    _archive(core, path)

    assert (areas.showroom / "2026" / name / "a.jpg").read_bytes() == b"a"
    assert (areas.archive / "2026" / name / "Camera" / "b.jpg").read_bytes() == b"b"


def test_the_same_name_from_two_devices_is_a_clash(core: Core, areas: Settings):
    for device in ("Camera", "Phone"):
        batch = _new_batch(core, device, BatchDate(2026, 10), "Walk")
        ours = areas.darkroom / batch / "PUBLISH" / "IMG_1.jpg"
        ours.write_bytes(device.encode())
        preview = core.preview(Publish(batch))
        carry_out(core, Publish(batch), OnClash.SKIP)
    shown = areas.showroom / "2026" / "2026-10 Walk" / "IMG_1.jpg"
    assert [c.taken_by for c in preview.clashes] == [shown]
    assert shown.read_bytes() == b"Camera"
    assert ours.read_bytes() == b"Phone"


def test_an_archived_device_folder_leaves_the_darkroom(core: Core, areas: Settings):
    batch = _new_batch(core, "Camera", BatchDate(2026, 10))
    (areas.darkroom / batch / "original.raw").write_bytes(b"raw")
    report = _archive(core, batch)
    assert report.archived == 1
    assert not (areas.darkroom / batch).exists()
    assert core.darkroom.read().children == ()


def test_a_rename_leaves_the_archive_and_showroom_at_the_old_name(
    core: Core, areas: Settings
):
    _new_batch(core, "Camera", BatchDate(2026, 10))
    batch = darkroom_path("2026/2026-10")
    for root in (areas.archive, areas.showroom):
        (root / "2026" / "2026-10" / "Camera").mkdir(parents=True)
    change = NameChange(title="Walk")
    carry_out(core, Rename(batch, change))
    assert (areas.darkroom / "2026/2026-10 Walk/Camera").is_dir()
    for root in (areas.archive, areas.showroom):
        assert (root / "2026/2026-10/Camera").is_dir()
        assert not (root / "2026" / "2026-10 Walk").exists()


def test_tidying_loose_media_keeps_publish(core: Core, areas: Settings):
    batch = _new_batch(core, "Camera", BatchDate(2026, 10))
    folder = areas.darkroom / batch
    for name in (
        "shot.cr3",
        "shot.jpg",
        "shot.xmp",
        "other.jpg",
        "clip.mp4",
        "PUBLISH/export.jpg",
    ):
        (folder / name).write_bytes(b"media")
    _tidy(core, batch)
    assert (folder / "PUBLISH/export.jpg").read_bytes() == b"media"
    for name in ("shot.cr3", "shot.jpg", "shot.xmp", "other.jpg"):
        assert (folder / "PHOTOS" / name).is_file()
    assert (folder / "VIDEOS/clip.mp4").is_file()


def test_one_event_with_two_devices_from_start_to_archive(core: Core, areas: Settings):
    devices, date = ("Camera", "Phone"), BatchDate(2026, 10)
    started = core.preview(NewBatch(devices, date))
    carry_out(core, NewBatch(devices, date))
    for device in devices:
        folder = areas.darkroom / started.path / device
        (folder / "IMG_1.jpg").write_bytes(device.encode())
        (folder / "PUBLISH" / f"{device}.jpg").write_bytes(b"edited " + device.encode())

    change = NameChange(title="Walk")
    renamed = core.preview(Rename(started.path, change))
    carry_out(core, Rename(started.path, change))
    walk = renamed.new_path
    assert renamed.devices == devices
    assert sorted(p.name for p in (areas.darkroom / "2026").iterdir()) == [
        "2026-10 Walk"
    ]

    _tidy(core, walk)  # both devices at once
    for device in devices:
        _publish(core, walk / device)
        _archive(core, walk / device)

    assert _contents(areas.darkroom) == {}
    assert _contents(areas.showroom) == {
        "2026/2026-10 Walk/Camera.jpg": b"edited Camera",
        "2026/2026-10 Walk/Phone.jpg": b"edited Phone",
    }
    assert _contents(areas.archive) == {
        "2026/2026-10 Walk/Camera/PHOTOS/IMG_1.jpg": b"Camera",
        "2026/2026-10 Walk/Phone/PHOTOS/IMG_1.jpg": b"Phone",
    }


# -- tidying photos of several files -------------------------------------------

MESSY = (
    "2026.10.12 Walk.jpg",
    "2026.10.12 Walk.xmp",
    "A.raf",
    "A.jpg",
    "A.xmp",
    "A.raf.dop",
    "IMG_1.jpg",
    "IMG_1.edit.jpg",
    "IMG_1.edit.xmp",
    "live.heic",
    "live.mov",
    "live.xmp",
    "live.mov.xmp",
    "join.raf",
    "PHOTOS/join.jpg",
    "VIDEOS/wrong.jpg",
    "VIDEOS/wrong.xmp",
    "PHOTOS/clip.mp4",
    "PHOTOS/clip.xmp",
    "sub/deep/b.cr3",
    "sub/deep/b.xmp",
    "orphan.xmp",
    "notes.txt",
    "PUBLISH/A.jpg",
)

TIDIED = (
    "PHOTOS/2026.10.12 Walk.jpg",
    "PHOTOS/2026.10.12 Walk.xmp",
    "PHOTOS/A.raf",
    "PHOTOS/A.jpg",
    "PHOTOS/A.xmp",
    "PHOTOS/A.raf.dop",
    "PHOTOS/IMG_1.jpg",
    "PHOTOS/IMG_1.edit.jpg",
    "PHOTOS/IMG_1.edit.xmp",
    "PHOTOS/live.heic",
    "VIDEOS/live.mov",
    "PHOTOS/live.xmp",
    "VIDEOS/live.mov.xmp",
    "PHOTOS/join.raf",
    "PHOTOS/join.jpg",
    "PHOTOS/wrong.jpg",
    "PHOTOS/wrong.xmp",
    "VIDEOS/clip.mp4",
    "VIDEOS/clip.xmp",
    "sub/deep/PHOTOS/b.cr3",
    "sub/deep/PHOTOS/b.xmp",
    "orphan.xmp",
    "notes.txt",
    "PUBLISH/A.jpg",
)

MOVING = [
    source for source, target in zip(MESSY, TIDIED, strict=True) if source != target
]


def _messy_batch(core: Core, areas: Settings, names=MESSY):
    path = _new_batch(core, "Camera", BatchDate(2026, 10), "Walk")
    folder = areas.darkroom / path
    for name in names:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(name.encode())
    return path, folder


def _contents(folder):
    """Every file below *folder* and what it holds."""
    return {
        p.relative_to(folder).as_posix(): p.read_bytes()
        for p in folder.rglob("*")
        if p.is_file()
    }


EVERYTHING_TIDIED = {
    target: s.encode() for s, target in zip(MESSY, TIDIED, strict=True)
}


class _StopAfter:
    def __init__(self, files: int) -> None:
        self.files, self.done = files, 0

    def progress(self, done: int, total: int, current) -> None:
        self.done = done

    def cancelled(self) -> bool:
        return self.done >= self.files


def test_tidying_a_messy_batch_loses_and_overwrites_nothing(
    core: Core, areas: Settings
):
    path, folder = _messy_batch(core, areas)
    preview = core.preview(Tidy(path))
    assert (preview.photos, preview.videos, preview.files) == (8, 2, len(MOVING))
    assert preview.clashes == preview.left_alone == ()
    report = _tidy(core, path)
    assert (report.photos_moved, report.videos_moved) == (8, 2)
    assert (report.files_moved, report.failed) == (len(MOVING), ())
    assert _contents(folder) == EVERYTHING_TIDIED
    assert core.preview(Tidy(path)).files == 0


def test_clashes_keep_every_file_as_it_was(core: Core, areas: Settings):
    taken = ("PHOTOS/A.raf.dop", "VIDEOS/live.mov.xmp", "PHOTOS/wrong.jpg")
    path, folder = _messy_batch(core, areas, (*MESSY, *taken))
    before = _contents(folder)
    preview = core.preview(Tidy(path))
    assert len(preview.clashes) == 3
    report = carry_out(core, Tidy(path), OnClash.SKIP)
    assert (report.skipped, report.failed) == (3, ())
    after = _contents(folder)
    assert sorted(after.values()) == sorted(before.values())
    # Each clashing photo or video is where it was, whole.
    for clash in preview.clashes:
        for file in clash.files:
            name = file.relative_to(path).as_posix()
            assert after[name] == before[name]


@pytest.mark.parametrize("files", range(len(MOVING) + 1))
def test_stopped_after_any_file_the_next_tidy_brings_all_together(
    core: Core, areas: Settings, files: int
):
    path, folder = _messy_batch(core, areas)
    _tidy_watched(areas, path, _StopAfter(files))
    _tidy(core, path)
    assert _contents(folder) == EVERYTHING_TIDIED


@pytest.mark.parametrize("failing", MOVING)
def test_after_any_file_fails_the_next_tidy_brings_all_together(
    core: Core, areas: Settings, failing: str, monkeypatch: pytest.MonkeyPatch
):
    path, folder = _messy_batch(core, areas)
    locked = folder / failing
    rename = os.rename

    def rename_unless_locked(source, target):
        if Path(source) == locked:
            raise PermissionError(13, "the file is in use")
        rename(source, target)

    with monkeypatch.context() as patched:
        patched.setattr(os, "rename", rename_unless_locked)
        report = _tidy(core, path)
    assert report.failed
    assert report.files_moved + len(report.failed) == len(MOVING)
    assert sorted(_contents(folder).values()) == sorted(EVERYTHING_TIDIED.values())
    _tidy(core, path)
    assert _contents(folder) == EVERYTHING_TIDIED


def test_the_untidy_count_is_what_tidy_would_move_or_clash_everywhere(
    core: Core, areas: Settings
):
    taken = ("PHOTOS/A.raf.dop", "VIDEOS/live.mov.xmp", "PHOTOS/wrong.jpg")
    path, _ = _messy_batch(core, areas, (*MESSY, *taken))
    views = [core.darkroom.read(path)]
    for view in views:
        views.extend(view.children)
    for view in views:
        preview = core.preview(Tidy(view.path))
        waiting = preview.photos + preview.videos + len(preview.clashes)
        assert view.untidy_total == waiting, view.path


@pytest.mark.parametrize(
    ("there", "arriving", "together"),
    [
        (
            "PHOTOS/A.mov",
            ("A.heic", "A.xmp"),
            {"VIDEOS/A.mov", "PHOTOS/A.heic", "PHOTOS/A.xmp"},
        ),
        (
            "VIDEOS/A.heic",
            ("A.mov", "A.xmp"),
            {"PHOTOS/A.heic", "VIDEOS/A.mov", "VIDEOS/A.xmp"},
        ),
    ],
)
@pytest.mark.parametrize("files", range(4))
def test_a_misplaced_namesake_never_takes_an_arriving_sidecar(
    core: Core, areas: Settings, there, arriving, together, files: int
):
    path, folder = _messy_batch(core, areas, (there, *arriving))
    _tidy_watched(areas, path, _StopAfter(files))
    _tidy(core, path)
    assert set(_contents(folder)) == together


def _walk_to_change(core: Core, areas: Settings) -> dict[str, Change]:
    """One change of each kind, on a batch that each would change."""
    folder = _new_batch(core, "Camera", BatchDate(2026, 10), "Walk")
    (areas.darkroom / folder / "a.jpg").write_bytes(b"a")
    (areas.darkroom / folder / "PUBLISH" / "b.jpg").write_bytes(b"b")
    batch = darkroom_path("2026/2026-10 Walk")
    return {
        "tidy": Tidy(batch),
        "publish": Publish(batch),
        "archive": Archive(batch),
        "rename": Rename(batch, NameChange(title="Hike")),
        "new_batch": NewBatch(("Camera",), BatchDate(2027, 1)),
        "add_devices": AddDevices(batch, ("Phone",)),
    }


def _everything(areas: Settings) -> dict[Path, bytes | None]:
    return {
        path: path.read_bytes() if path.is_file() else None
        for root in (areas.darkroom, areas.showroom, areas.archive)
        for path in root.rglob("*")
    }


KINDS = ("tidy", "publish", "archive", "rename", "new_batch", "add_devices")


@pytest.mark.parametrize("kind", KINDS)
def test_a_change_that_was_not_agreed_to_changes_nothing(
    core: Core, areas: Settings, kind: str
):
    change = _walk_to_change(core, areas)[kind]
    before = _everything(areas)

    job = core.start_job(change, Fingerprint("000000000000"))
    job = core.jobs.wait(job.id, timeout=30)

    assert job.outcome is JobOutcome.REFUSED
    assert isinstance(job.error, PlanChanged)
    assert _everything(areas) == before


@pytest.mark.parametrize("kind", KINDS)
def test_no_change_starts_while_another_program_changes_files(
    core: Core, areas: Settings, tmp_path: Path, kind: str
):
    change = _walk_to_change(core, areas)[kind]
    agreed = core.preview(change).fingerprint
    before = _everything(areas)

    with (
        RunLock(tmp_path / "data").held("archive"),
        pytest.raises(RunInProgress, match="archive"),
    ):
        core.start_job(change, agreed)

    assert _everything(areas) == before


def test_a_new_device_is_stored_in_the_job_s_turn(
    areas: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    core = open_core(tmp_path / "config", tmp_path / "data", tmp_path / "logs")
    core.settings.store(replace(areas, devices=DeviceNames("Camera")))
    held: list[str | None] = []
    save = YamlSettingsStore.save

    def watched(store: YamlSettingsStore, settings: Settings) -> None:
        going_on = core.jobs.going_on()
        held.append(going_on.action if going_on else None)
        save(store, settings)

    monkeypatch.setattr(YamlSettingsStore, "save", watched)
    carry_out(core, NewBatch(("Drone",), BatchDate(2026, 10)))

    assert held == ["new_batch"]
