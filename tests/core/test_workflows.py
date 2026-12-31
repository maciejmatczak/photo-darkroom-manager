"""Whole workflows through the front door, on real folders.

Each test builds a core over a temporary darkroom, showroom and archive and
calls the use cases the way a client does: prepare, then run what the
preview's fingerprint names. They cover what spans several use cases: the
same batch published and archived under each device, a rename that leaves
the other areas alone, and a tidy that keeps ``PUBLISH``.
"""

from pathlib import Path

import pytest

from photo_darkroom_manager.core import (
    ArchiveReport,
    BatchDate,
    Core,
    Counts,
    NameChange,
    Settings,
    StopOrSkip,
    StopSkipOrReplace,
    build_core,
    darkroom_path,
)
from photo_darkroom_manager.core.ports.file_transfer import RunWatch


class _Quiet:
    """A ``RunWatch`` that wants nothing and never stops."""

    def progress(self, done: int, total: int, current: Path | None) -> None:
        pass

    def cancelled(self) -> bool:
        return False


QUIET: RunWatch = _Quiet()


@pytest.fixture
def areas(tmp_path: Path) -> Settings:
    folders = [tmp_path / name for name in ("darkroom", "showroom", "archive")]
    for folder in folders:
        folder.mkdir()
    darkroom, showroom, archive = folders
    return Settings(darkroom, showroom, archive)


@pytest.fixture
def core(areas: Settings, tmp_path: Path) -> Core:
    return build_core(areas, tmp_path / "logs", tmp_path / "data")


def _new_batch(core: Core, device: str, date: BatchDate, title: str | None = None):
    preview = core.starting_batch.prepare(device, date, title)
    core.starting_batch.run(device, date, title, preview.fingerprint)
    return preview.path


def _tidy(core: Core, path):
    preview = core.tidying.prepare(path)
    return core.tidying.run(path, preview.fingerprint, StopOrSkip.STOP, QUIET)


def _publish(core: Core, path):
    preview = core.publishing.prepare(path)
    return core.publishing.run(path, preview.fingerprint, StopSkipOrReplace.STOP, QUIET)


def _archive(core: Core, path) -> ArchiveReport:
    preview = core.archiving.prepare(path)
    return core.archiving.run(path, preview.fingerprint, StopOrSkip.STOP, QUIET)


def test_a_new_batch_is_seen_from_the_darkroom_down(core: Core, areas: Settings):
    assert core.overview.darkroom().children == ()
    path = _new_batch(core, "Camera", BatchDate(2026, 10))
    assert path == darkroom_path("Camera/2026/2026-10")
    (areas.darkroom / path / "loose.jpg").write_bytes(b"image")
    view = core.overview.darkroom()
    device = view.children[0]
    year = device.children[0]
    batch = year.children[0]
    assert [v.path for v in (device, year, batch)] == [
        darkroom_path("Camera"),
        darkroom_path("Camera/2026"),
        path,
    ]
    assert all(v.total == Counts(photos=1) for v in (view, device, year, batch))
    assert all(v.untidy_total == 1 for v in (view, device, year, batch))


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
        "PUBLISH/edit.jpg",
        "PUBLISH/sub/edit.jpg",
        "sub/PUBLISH/edit.jpg",
        "PHOTOS/deep/d.jpg",
        "notes.txt",
    ):
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(name.encode())

    views = [core.overview.folder(batch)]
    for view in views:
        views.extend(view.children)
    for view in views:
        preview = core.tidying.prepare(view.path)
        waiting = preview.photos + preview.videos + len(preview.clashes)
        assert view.untidy_total == waiting, view.path
    assert views[0].untidy_total == 11


def test_devices_share_an_album_and_archive_apart(core: Core, areas: Settings):
    album = areas.showroom / "2026" / "2026-10 Walk"
    for device in ("Camera", "Phone"):
        batch = _new_batch(core, device, BatchDate(2026, 10), "Walk")
        folder = areas.darkroom / batch
        (folder / "PUBLISH" / f"{device}.jpg").write_bytes(device.encode())
        (folder / "PHOTOS" / "nested").mkdir(parents=True)
        (folder / "PHOTOS" / "nested" / "original.raw").write_bytes(b"raw")

        assert core.publishing.prepare(batch).showroom_path == album
        _publish(core, batch)

        nested = batch / "PHOTOS" / "nested"
        kept = areas.archive / "2026" / "2026-10 Walk" / device / "PHOTOS" / "nested"
        assert core.archiving.prepare(nested).archive_path == kept
        _archive(core, nested)
        assert (kept / "original.raw").read_bytes() == b"raw"
    assert sorted(p.name for p in album.iterdir()) == ["Camera.jpg", "Phone.jpg"]


def test_the_same_name_from_two_devices_is_a_clash(core: Core, areas: Settings):
    for device in ("Camera", "Phone"):
        batch = _new_batch(core, device, BatchDate(2026, 10), "Walk")
        ours = areas.darkroom / batch / "PUBLISH" / "IMG_1.jpg"
        ours.write_bytes(device.encode())
        preview = core.publishing.prepare(batch)
        core.publishing.run(batch, preview.fingerprint, StopSkipOrReplace.SKIP, QUIET)
    shown = areas.showroom / "2026" / "2026-10 Walk" / "IMG_1.jpg"
    assert [c.taken_by for c in preview.clashes] == [shown]
    assert shown.read_bytes() == b"Camera"
    assert ours.read_bytes() == b"Phone"


def test_a_fully_archived_batch_leaves_the_darkroom(core: Core, areas: Settings):
    batch = _new_batch(core, "Camera", BatchDate(2026, 10))
    (areas.darkroom / batch / "original.raw").write_bytes(b"raw")
    report = _archive(core, batch)
    assert report.archived == 1
    assert not (areas.darkroom / batch).exists()
    assert core.overview.folder(darkroom_path("Camera/2026")).children == ()


def test_a_rename_leaves_the_archive_and_showroom_at_the_old_name(
    core: Core, areas: Settings
):
    batch = _new_batch(core, "Camera", BatchDate(2026, 10))
    for root in (areas.archive, areas.showroom):
        (root / "2026" / "2026-10" / "Camera").mkdir(parents=True)
    change = NameChange(title="Walk")
    preview = core.renaming.prepare(batch, change)
    core.renaming.run(batch, change, preview.fingerprint)
    assert (areas.darkroom / "Camera/2026/2026-10 Walk").is_dir()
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
