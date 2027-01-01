"""The kept tree after changes equals a tree read fresh."""

import shutil
from pathlib import Path

import pytest

from photo_darkroom_manager.core import (
    DARKROOM,
    Settings,
    StopOrSkip,
    darkroom_path,
    open_setup,
)
from photo_darkroom_manager.server.current_core import CurrentCore
from photo_darkroom_manager.server.current_tree import CurrentTree

BATCH = "Camera/2026/2026-10 Walk"


class Watch:
    def progress(self, done, total, current):
        pass

    def cancelled(self):
        return False


def write(path: Path, content: str = "x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


@pytest.fixture
def current_core(tmp_path, roots) -> CurrentCore:
    setup = open_setup(tmp_path / "config")
    setup.store(Settings(roots.darkroom, roots.showroom, roots.archive))
    return CurrentCore(setup)


@pytest.fixture
def batch(darkroom_root) -> Path:
    batch = darkroom_root / BATCH
    write(batch / "a.jpg")
    write(batch / "a.xmp")
    write(batch / "clip.mp4")
    write(batch / "PHOTOS" / "shot.mov")
    write(batch / "VIDEOS" / "still.jpg")
    write(batch / "day two" / "b.jpg")
    write(batch / "day two" / "PHOTOS" / "c.mp4")
    write(batch / "PUBLISH" / "a.jpg")
    # A clash: this one stays where it is.
    write(batch / "z.jpg", "ours")
    write(batch / "PHOTOS" / "z.jpg", "other")
    write(darkroom_root / "Phone" / "2026" / "2026-10 Walk" / "p.jpg")
    return batch


def fresh(current_core):
    return current_core.core().overview.darkroom()


@pytest.mark.parametrize(
    "folder",
    [
        BATCH,
        f"{BATCH}/PHOTOS",
        f"{BATCH}/VIDEOS",
        f"{BATCH}/day two",
        f"{BATCH}/day two/PHOTOS",
    ],
)
def test_after_every_kind_of_tidy(current_core, batch, folder):
    tree = CurrentTree(current_core)
    before = tree.read()
    tidying = current_core.core().tidying
    path = darkroom_path(folder)
    preview = tidying.prepare(path)

    report = tidying.run(path, preview.fingerprint, StopOrSkip.SKIP, Watch())
    tree.update(report.changed)

    assert report.files_moved > 0
    assert tree.kept() == fresh(current_core)
    assert tree.kept() != before


def test_only_the_changed_folder_is_read_again(current_core, batch, darkroom_root):
    tree = CurrentTree(current_core)
    tree.read()
    write(darkroom_root / "Phone" / "2026" / "2026-10 Walk" / "unseen.jpg")
    write(batch / "new.jpg")

    tree.update([darkroom_path(BATCH)])

    kept, now = tree.kept().total, fresh(current_core).total
    assert kept and now and kept.photos == now.photos - 1


@pytest.mark.parametrize(
    "change",
    [
        "new batch",
        "new device",
        "gone batch",
        "gone device",
        "other letter case",
        "gone folder in a batch",
    ],
)
def test_folders_that_came_or_went(current_core, batch, darkroom_root, change):
    tree = CurrentTree(current_core)
    tree.read()
    changed = BATCH
    if change == "new batch":
        changed = "Camera/2026/2026-11 Forest"
        write(darkroom_root / changed / "x.jpg")
    elif change == "new device":
        changed = "Drone/2026/2026-11 Sky"
        write(darkroom_root / changed / "x.jpg")
    elif change == "gone batch":
        shutil.rmtree(batch)
    elif change == "gone device":
        shutil.rmtree(darkroom_root / "Camera")
    elif change == "other letter case":
        batch.rename(batch.with_name("2026-10 WALK"))
        changed = "Camera/2026/2026-10 WALK"
    else:
        changed = f"{BATCH}/day two"
        shutil.rmtree(batch / "day two")

    tree.update([darkroom_path(changed)])

    assert tree.kept() == fresh(current_core)


def test_the_whole_darkroom_can_be_the_changed_folder(current_core, batch):
    tree = CurrentTree(current_core)
    tree.read()
    write(batch / "new.jpg")

    tree.update([DARKROOM])

    assert tree.kept() == fresh(current_core)


def test_when_swapping_fails_everything_is_read_again(
    current_core, batch, darkroom_root
):
    tree = CurrentTree(current_core)
    tree.read()
    away = darkroom_root.with_name("away")
    darkroom_root.rename(away)

    tree.update([darkroom_path(BATCH)])  # must not raise

    away.rename(darkroom_root)
    write(batch / "new.jpg")
    assert tree.kept() == fresh(current_core)


def test_update_before_any_read_reads_nothing(current_core, batch):
    tree = CurrentTree(current_core)

    tree.update([darkroom_path(BATCH)])

    assert tree.kept() == fresh(current_core)
