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

WALK = "2026/2026-10 Walk"
CAMERA = f"{WALK}/Camera"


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
def camera(darkroom_root) -> Path:
    camera = darkroom_root / CAMERA
    write(camera / "a.jpg")
    write(camera / "a.xmp")
    write(camera / "clip.mp4")
    write(camera / "PHOTOS" / "shot.mov")
    write(camera / "VIDEOS" / "still.jpg")
    write(camera / "day two" / "b.jpg")
    write(camera / "day two" / "PHOTOS" / "c.mp4")
    write(camera / "PUBLISH" / "a.jpg")
    # A clash: this one stays where it is.
    write(camera / "z.jpg", "ours")
    write(camera / "PHOTOS" / "z.jpg", "other")
    write(darkroom_root / "2026" / "2026-10 Walk" / "Phone" / "p.jpg")
    return camera


def fresh(current_core):
    return current_core.core().overview.darkroom()


@pytest.mark.parametrize(
    "folder",
    [
        CAMERA,
        f"{CAMERA}/PHOTOS",
        f"{CAMERA}/VIDEOS",
        f"{CAMERA}/day two",
        f"{CAMERA}/day two/PHOTOS",
    ],
)
def test_after_every_kind_of_tidy(current_core, camera, folder):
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


def test_only_the_changed_folder_is_read_again(current_core, camera, darkroom_root):
    tree = CurrentTree(current_core)
    tree.read()
    write(darkroom_root / "2026" / "2026-10 Walk" / "Phone" / "unseen.jpg")
    write(camera / "new.jpg")

    tree.update([darkroom_path(CAMERA)])

    kept, now = tree.kept().total, fresh(current_core).total
    assert kept and now and kept.photos == now.photos - 1


@pytest.mark.parametrize(
    "change",
    [
        "new batch",
        "new device",
        "gone device",
        "gone batch",
        "other letter case",
        "gone folder in a batch",
    ],
)
def test_folders_that_came_or_went(current_core, camera, darkroom_root, change):
    tree = CurrentTree(current_core)
    tree.read()
    changed = CAMERA
    if change == "new batch":
        changed = "2026/2026-11 Forest/Camera"
        write(darkroom_root / changed / "x.jpg")
    elif change == "new device":
        changed = f"{WALK}/Drone"
        write(darkroom_root / changed / "x.jpg")
    elif change == "gone device":
        shutil.rmtree(camera)
    elif change == "gone batch":
        shutil.rmtree(camera.parent)
    elif change == "other letter case":
        camera.parent.rename(camera.parent.with_name("2026-10 WALK"))
        changed = "2026/2026-10 WALK"
    else:
        changed = f"{CAMERA}/day two"
        shutil.rmtree(camera / "day two")

    tree.update([darkroom_path(changed)])

    assert tree.kept() == fresh(current_core)


def test_the_whole_darkroom_can_be_the_changed_folder(current_core, camera):
    tree = CurrentTree(current_core)
    tree.read()
    write(camera / "new.jpg")

    tree.update([DARKROOM])

    assert tree.kept() == fresh(current_core)


def test_when_swapping_fails_everything_is_read_again(
    current_core, camera, darkroom_root
):
    tree = CurrentTree(current_core)
    tree.read()
    away = darkroom_root.with_name("away")
    darkroom_root.rename(away)

    tree.update([darkroom_path(CAMERA)])  # must not raise

    away.rename(darkroom_root)
    write(camera / "new.jpg")
    assert tree.kept() == fresh(current_core)


def test_update_before_any_read_reads_nothing(current_core, camera):
    tree = CurrentTree(current_core)

    tree.update([darkroom_path(CAMERA)])

    assert tree.kept() == fresh(current_core)
