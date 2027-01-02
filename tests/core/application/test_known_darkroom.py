"""Tests for the known darkroom: what is kept, what is read again, and that
nothing older ever replaces something newer.

It reads real folders through ``Overview``. ``Reads`` counts the readings and
can hold one after it has seen the disk, which is how a reading under way is
played.
"""

import shutil
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from photo_darkroom_manager.core.application.known_darkroom import KnownDarkroom
from photo_darkroom_manager.core.application.overview import Overview
from photo_darkroom_manager.core.domain.darkroom import Darkroom, NoSuchFolder
from photo_darkroom_manager.core.domain.darkroom_path import (
    DARKROOM,
    DarkroomPath,
    darkroom_path,
)
from photo_darkroom_manager.core.domain.folder_view import FolderView
from photo_darkroom_manager.core.domain.settings import NotReady
from photo_darkroom_manager.core.domain.tidy_recipe import TidyRecipe

from .conftest import write

WALK = "2026/2026-10 Walk"
CAMERA = darkroom_path(f"{WALK}/Camera")
PHONE = darkroom_path(f"{WALK}/Phone")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    root = tmp_path / "darkroom"
    write(root / CAMERA / "a.jpg")
    write(root / CAMERA / "day two" / "b.jpg")
    write(root / PHONE / "p.jpg")
    return root


@pytest.fixture
def overview(root: Path) -> Overview:
    darkroom = Darkroom(root)
    return Overview(darkroom, TidyRecipe(darkroom))


class Held:
    """One reading held after it saw the disk."""

    def __init__(self) -> None:
        self.reached = threading.Event()
        self.may_end = threading.Event()


class Reads:
    def __init__(self, overview: Overview) -> None:
        self._overview = overview
        self.asked: list[str] = []
        self._held: list[tuple[DarkroomPath, Held]] = []
        self.fail: BaseException | None = None

    def hold(self, path: DarkroomPath = DARKROOM) -> Held:
        """Hold the next reading of *path*."""
        held = Held()
        self._held.append((path, held))
        return held

    def __call__(self, path: DarkroomPath) -> FolderView:
        self.asked.append(path.as_posix())
        held = next((h for h in self._held if h[0] == path), None)
        if held:
            self._held.remove(held)
        fail = self.fail
        view = None if fail else self._overview.folder(path)
        if held:
            held[1].reached.set()
            assert held[1].may_end.wait(10)
        if fail:
            raise fail
        assert view is not None
        return view


@pytest.fixture
def reads(overview: Overview) -> Reads:
    return Reads(overview)


@pytest.fixture
def known(reads: Reads, overview: Overview) -> KnownDarkroom:
    return KnownDarkroom(reads, check=lambda: None, actions=lambda: overview.actions)


class Asking:
    """A call on a thread of its own."""

    def __init__(self, call: Callable[[], Any]) -> None:
        self.answer: Any = None
        self.error: BaseException | None = None
        self._call = call
        self._thread = threading.Thread(target=self._run)
        self._thread.start()

    def _run(self) -> None:
        try:
            self.answer = self._call()
        except BaseException as error:
            self.error = error

    def goes_on(self) -> bool:
        self._thread.join(0.2)
        return self._thread.is_alive()

    def get(self) -> Any:
        self._thread.join(10)
        assert not self._thread.is_alive()
        if self.error:
            raise self.error
        return self.answer


def waiting_askers(known: KnownDarkroom) -> threading.Semaphore:
    """Released once for each asker that starts to wait for a reading."""
    waiting = threading.Semaphore(0)
    wait = known._state.wait

    def counted(timeout: float | None = None) -> bool:
        waiting.release()  # the lock is held until the wait has begun
        return wait(timeout)

    known._state.wait = counted  # ty: ignore[invalid-assignment]
    return waiting


def photos(view: FolderView) -> int:
    assert view.total is not None
    return view.total.photos


def test_everything_is_read_first_and_then_it_answers_from_memory(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    assert photos(known.tree()) == 3
    write(root / CAMERA / "unseen.jpg")

    assert photos(known.tree()) == 3
    assert reads.asked == ["."]


def test_one_folder_of_the_tree_in_any_letter_case(
    known: KnownDarkroom, reads: Reads
) -> None:
    folder = known.tree(darkroom_path("2026/2026-10 walk/camera"))

    assert folder.path == CAMERA
    assert reads.asked == ["."]
    with pytest.raises(NoSuchFolder):
        known.tree(darkroom_path(f"{WALK}/Drone"))


def test_reading_again_counts_only_when_something_differs(
    known: KnownDarkroom, root: Path
) -> None:
    known.tree()
    version = known.version
    known.read()
    known.read(CAMERA)
    assert known.version == version

    write(root / CAMERA / "new.jpg")
    assert photos(known.read()) == 4

    assert known.version == version + 1
    assert photos(known.tree()) == 4


def test_one_folder_read_again_is_kept(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    known.tree()
    write(root / CAMERA / "new.jpg")
    write(root / PHONE / "unseen.jpg")

    assert photos(known.read(CAMERA)) == 3

    assert photos(known.tree()) == 4
    assert reads.asked == [".", CAMERA.as_posix()]


def test_a_folder_found_gone_leaves_what_is_known(
    known: KnownDarkroom, root: Path
) -> None:
    known.tree()
    shutil.rmtree(root / PHONE)

    with pytest.raises(NoSuchFolder):
        known.read(PHONE)

    with pytest.raises(NoSuchFolder):
        known.tree(PHONE)


def test_one_folder_read_when_nothing_is_known_keeps_nothing(
    known: KnownDarkroom, reads: Reads
) -> None:
    assert known.read(CAMERA).path == CAMERA
    assert known.version == 0

    known.tree()

    assert reads.asked == [CAMERA.as_posix(), "."]


def test_only_the_changed_folders_are_read_again(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    known.tree()
    write(root / PHONE / "unseen.jpg")
    write(root / CAMERA / "new.jpg")
    version = known.version

    known.update([CAMERA])

    assert photos(known.tree()) == 4
    assert known.version == version + 1
    assert reads.asked == [".", CAMERA.as_posix()]


@pytest.mark.parametrize(
    "change",
    [
        "new batch",
        "new device",
        "gone device",
        "gone batch",
        "other letter case",
        "gone folder in a batch",
        "everything",
    ],
)
def test_folders_that_came_or_went(
    known: KnownDarkroom, overview: Overview, root: Path, change: str
) -> None:
    known.tree()
    changed = CAMERA.as_posix()
    if change == "new batch":
        changed = "2026/2026-11 Forest/Camera"
        write(root / changed / "x.jpg")
    elif change == "new device":
        changed = f"{WALK}/Drone"
        write(root / changed / "x.jpg")
    elif change == "gone device":
        shutil.rmtree(root / CAMERA)
    elif change == "gone batch":
        shutil.rmtree(root / WALK)
    elif change == "other letter case":
        (root / WALK).rename(root / "2026" / "2026-10 WALK")
        changed = "2026/2026-10 WALK"
    elif change == "gone folder in a batch":
        changed = f"{CAMERA.as_posix()}/day two"
        shutil.rmtree(root / changed)
    else:
        changed = ""
        write(root / CAMERA / "new.jpg")

    known.update([darkroom_path(changed)])

    assert known.tree() == overview.folder(DARKROOM)


def test_an_update_when_nothing_is_known_reads_nothing_but_is_a_change(
    known: KnownDarkroom, reads: Reads
) -> None:
    known.update([CAMERA])

    assert (known.version, reads.asked) == (1, [])


def test_an_update_of_nothing_changes_nothing(known: KnownDarkroom) -> None:
    known.update([])

    assert known.version == 0


def test_when_swapping_fails_everything_is_read_again(
    known: KnownDarkroom, root: Path
) -> None:
    known.tree()
    version = known.version
    away = root.with_name("away")
    root.rename(away)

    known.update([CAMERA])  # must not raise

    assert known.version > version
    away.rename(root)
    write(root / CAMERA / "new.jpg")
    assert photos(known.tree()) == 4


def test_an_update_never_raises_when_there_is_nothing_to_read_with(
    reads: Reads, overview: Overview
) -> None:
    refuse = False

    def check() -> None:
        if refuse:
            raise NotReady({"darkroom": "gone"})

    known = KnownDarkroom(reads, check, lambda: overview.actions)
    known.tree()
    refuse = True

    known.update([CAMERA])

    with pytest.raises(NotReady):
        known.tree()
    refuse = False
    known.tree()
    assert reads.asked == [".", "."]


def test_forgetting_is_a_change_and_everything_is_read_again(
    known: KnownDarkroom, reads: Reads
) -> None:
    known.tree()
    known.forget()

    known.tree()

    assert (known.version, reads.asked) == (1, [".", "."])


def test_the_kept_tree_does_not_wait_for_a_reading(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    before = known.tree()
    write(root / CAMERA / "new.jpg")
    held = reads.hold()
    reading = Asking(known.read)
    assert held.reached.wait(10)

    assert known.tree() == before

    held.may_end.set()
    assert photos(reading.get()) == 4


@pytest.mark.parametrize("known_before", [False, True])
def test_a_folder_changed_during_a_reading_is_read_again_before_it_is_taken(
    known: KnownDarkroom, reads: Reads, root: Path, known_before: bool
) -> None:
    if known_before:
        known.tree()
    held = reads.hold()
    reading = Asking(known.read)
    assert held.reached.wait(10)
    write(root / CAMERA / "new.jpg")

    known.update([CAMERA])
    held.may_end.set()

    assert photos(reading.get()) == 4
    assert photos(known.tree()) == 4


def test_a_folder_changed_after_a_reading_is_swapped_into_it(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    held = reads.hold()
    reading = Asking(known.read)
    assert held.reached.wait(10)
    write(root / CAMERA / "new.jpg")
    held.may_end.set()
    assert photos(reading.get()) == 3  # it saw the folder before the change

    known.update([CAMERA])

    assert photos(known.tree()) == 4


def test_a_folder_read_during_a_reading_of_everything_stays_as_read(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    known.tree()
    held = reads.hold()
    reading = Asking(known.read)
    assert held.reached.wait(10)
    write(root / CAMERA / "new.jpg")

    known.read(CAMERA)
    held.may_end.set()

    assert photos(reading.get()) == 4
    assert photos(known.tree()) == 4


def test_an_older_reading_of_a_folder_never_lands_on_a_newer_one(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    known.tree()
    held = reads.hold(CAMERA)
    older = Asking(lambda: known.read(CAMERA))
    assert held.reached.wait(10)
    write(root / CAMERA / "new.jpg")

    newer = Asking(lambda: known.update([CAMERA]))
    assert newer.goes_on()  # it waits for the older one to be swapped in
    held.may_end.set()
    older.get()
    newer.get()

    assert photos(known.tree()) == 4


def test_a_reading_begun_before_forgetting_is_not_taken(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    held = reads.hold()
    reading = Asking(known.tree)
    assert held.reached.wait(10)
    write(root / CAMERA / "new.jpg")

    known.forget()
    held.may_end.set()

    assert photos(reading.get()) == 4
    assert photos(known.tree()) == 4
    assert reads.asked == [".", "."]


def test_a_folder_read_begun_before_forgetting_is_read_again(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    held = reads.hold(CAMERA)
    reading = Asking(lambda: known.read(CAMERA))
    assert held.reached.wait(10)
    write(root / CAMERA / "new.jpg")

    known.forget()
    held.may_end.set()

    assert photos(reading.get()) == 3
    assert reads.asked == [CAMERA.as_posix()] * 2


def test_who_asks_to_read_during_a_reading_gets_a_newer_one_shared_by_all(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    waiting = waiting_askers(known)
    held = reads.hold()
    first = Asking(known.read)
    assert held.reached.wait(10)
    write(root / CAMERA / "new.jpg")

    others = [Asking(known.read) for _ in range(8)]
    for _ in others:
        assert waiting.acquire(timeout=10)
    held.may_end.set()

    assert photos(first.get()) == 3
    assert [photos(other.get()) for other in others] == [4] * 8
    assert reads.asked == [".", "."]


def test_who_asks_for_the_known_tree_shares_the_reading_under_way(
    known: KnownDarkroom, reads: Reads
) -> None:
    waiting = waiting_askers(known)
    held = reads.hold()
    askers = [Asking(known.read)]
    assert held.reached.wait(10)

    askers += [Asking(known.tree) for _ in range(8)]
    for _ in askers[1:]:
        assert waiting.acquire(timeout=10)
    held.may_end.set()

    assert len({asker.get() for asker in askers}) == 1
    assert reads.asked == ["."]


def test_a_reading_that_fails_fails_for_all_who_wait_and_can_be_asked_again(
    known: KnownDarkroom, reads: Reads
) -> None:
    waiting = waiting_askers(known)
    reads.fail = NoSuchFolder(DARKROOM)
    held = reads.hold()
    first = Asking(known.tree)
    assert held.reached.wait(10)
    second = Asking(known.tree)
    assert waiting.acquire(timeout=10)
    held.may_end.set()

    for asker in (first, second):
        with pytest.raises(NoSuchFolder):
            asker.get()
    assert reads.asked == ["."]
    reads.fail = None
    assert photos(known.tree()) == 3


def test_a_reading_cut_off_leaves_nobody_waiting(
    known: KnownDarkroom, reads: Reads
) -> None:
    waiting = waiting_askers(known)
    reads.fail = KeyboardInterrupt()
    held = reads.hold()
    first = Asking(known.tree)
    assert held.reached.wait(10)
    second = Asking(known.tree)
    assert waiting.acquire(timeout=10)
    reads.fail = None
    held.may_end.set()

    with pytest.raises(KeyboardInterrupt):
        first.get()
    assert photos(second.get()) == 3


def test_a_failed_reading_keeps_what_was_known(
    known: KnownDarkroom, root: Path
) -> None:
    before = known.tree()
    root.rename(root.with_name("away"))

    with pytest.raises(NoSuchFolder):
        known.read()

    assert known.tree() == before
