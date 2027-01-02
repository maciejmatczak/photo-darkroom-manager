"""Contract: file actions never lose user files and report what changed.

Each test prepares and runs an action through the core, then compares the
whole workspace (darkroom, showroom and archive) before and after.
"""

import hashlib
from collections import Counter
from pathlib import Path

import pytest
from conftest import PhotoSetup

from photo_darkroom_manager.core import (
    Core,
    DarkroomPath,
    StopOrSkip,
    StoppedOnClashes,
    StopSkipOrReplace,
    darkroom_path,
)
from photo_darkroom_manager.core.domain.darkroom import PHOTOS_FOLDER
from photo_darkroom_manager.core.ports.file_transfer import RunWatch

YEAR = Path("2026")
TIDY_BASIC = YEAR / "2026-03 tidy basic moves jpg and xmp" / "Camera"
ARCHIVE_BASIC = YEAR / "2026-03 archive basic success" / "Camera"
ARCHIVE_CONFLICT = YEAR / "2026-03 archive will fail on conflict" / "Camera"
PUBLISH_BASIC = YEAR / "2026-03 publish basic success" / "Camera"


class _Quiet:
    def progress(self, done: int, total: int, current: Path | None) -> None:
        pass

    def cancelled(self) -> bool:
        return False


QUIET: RunWatch = _Quiet()


def _path(relative: Path) -> DarkroomPath:
    return darkroom_path(relative.as_posix())


def _roots(setup: PhotoSetup) -> list[Path]:
    return [setup.roots.darkroom, setup.roots.showroom, setup.roots.archive]


def _contents(setup: PhotoSetup) -> Counter[tuple[str, str]]:
    """Multiset of (file name, content hash) across all three roots."""
    out: Counter[tuple[str, str]] = Counter()
    for root in _roots(setup):
        for p in root.rglob("*"):
            if p.is_file():
                out[(p.name, hashlib.sha256(p.read_bytes()).hexdigest())] += 1
    return out


def _snapshot(setup: PhotoSetup) -> dict[Path, bytes]:
    """Exact layout: every file path and its bytes, across all three roots."""
    return {
        p: p.read_bytes()
        for root in _roots(setup)
        for p in root.rglob("*")
        if p.is_file()
    }


def _run(core: Core, name: str, relative: Path, choice=StopOrSkip.STOP):
    path = _path(relative)
    service = getattr(core, name)
    preview = service.prepare(path)
    return service.run(path, preview.fingerprint, choice, QUIET)


def test_tidy_keeps_every_file(photo_setup: PhotoSetup) -> None:
    photo_setup.darkroom_has_dir(TIDY_BASIC)
    before = _contents(photo_setup)
    report = _run(photo_setup.core, "tidying", TIDY_BASIC)
    assert report.photos_moved > 0
    assert _contents(photo_setup) == before


def test_archive_keeps_every_file(photo_setup: PhotoSetup) -> None:
    photo_setup.darkroom_has_dir(ARCHIVE_BASIC)
    before = _contents(photo_setup)
    report = _run(photo_setup.core, "archiving", ARCHIVE_BASIC)
    assert report.archived > 0
    assert _contents(photo_setup) == before


def test_publish_keeps_every_file(photo_setup: PhotoSetup) -> None:
    photo_setup.darkroom_has_dir(PUBLISH_BASIC)
    before = _contents(photo_setup)
    report = _run(photo_setup.core, "publishing", PUBLISH_BASIC, StopSkipOrReplace.STOP)
    assert report.published > 0
    assert _contents(photo_setup) == before


def test_archive_subfolder_leaves_rest_of_batch(photo_setup: PhotoSetup) -> None:
    camera = photo_setup.darkroom_has_dir(ARCHIVE_BASIC)
    photos = camera / PHOTOS_FOLDER
    others = {p for p in camera.rglob("*") if p.is_file() and photos not in p.parents}
    assert others
    _run(photo_setup.core, "archiving", ARCHIVE_BASIC / PHOTOS_FOLDER)
    assert not photos.exists() or not any(photos.rglob("*.*"))
    assert all(p.is_file() for p in others)


def test_clashes_when_stopping_leave_disk_unchanged(photo_setup: PhotoSetup) -> None:
    photo_setup.darkroom_has_dir(ARCHIVE_CONFLICT)
    before = _snapshot(photo_setup)
    preview = photo_setup.core.archiving.prepare(_path(ARCHIVE_CONFLICT))
    assert preview.clashes
    with pytest.raises(StoppedOnClashes):
        _run(photo_setup.core, "archiving", ARCHIVE_CONFLICT)
    assert _snapshot(photo_setup) == before


def test_each_report_names_the_folders_to_read_again(photo_setup: PhotoSetup) -> None:
    """A successful file action says which folder of the darkroom changed."""
    cases = [
        ("tidying", TIDY_BASIC),
        ("archiving", ARCHIVE_BASIC),
        ("publishing", PUBLISH_BASIC),
    ]
    for name, relative in cases:
        photo_setup.darkroom_has_dir(relative)
        report = _run(photo_setup.core, name, relative)
        assert report.changed, relative
        for changed in report.changed:
            below = changed.as_posix()
            ok = below in ("", ".") or _path(relative).as_posix().startswith(below)
            assert ok, (relative, changed)
