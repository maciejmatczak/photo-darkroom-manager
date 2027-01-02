"""Tests for the known darkroom: what is kept, what is read again, and that
nothing older ever replaces something newer.

It reads real folders through ``Overview``. ``Reads`` counts the readings and
can hold one after it has seen the disk, which is how a reading under way is
played.
"""

import shutil
import threading
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest

from photo_darkroom_manager.core.application.known_darkroom import (
    KnownDarkroom,
    KnownTree,
    _at,
)
from photo_darkroom_manager.core.application.overview import Overview
from photo_darkroom_manager.core.domain.darkroom import Darkroom, NoSuchFolder
from photo_darkroom_manager.core.domain.darkroom_path import (
    DARKROOM,
    DarkroomPath,
    darkroom_path,
)
from photo_darkroom_manager.core.domain.folder_view import AreaFolder, FolderView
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


def tree_of(known: KnownDarkroom, path: DarkroomPath = DARKROOM) -> FolderView:
    """The folder as it is kept, read first when nothing is."""
    known._check()
    if not known.has_tree:
        known.read()
    assert known._tree is not None
    return _at(known._tree, path)


def photos(view: FolderView) -> int:
    assert view.total is not None
    return view.total.photos


def test_everything_is_read_first_and_then_it_answers_from_memory(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    assert photos(tree_of(known)) == 3
    write(root / CAMERA / "unseen.jpg")

    assert photos(tree_of(known)) == 3
    assert reads.asked == ["."]


def test_one_folder_of_the_tree_in_any_letter_case(
    known: KnownDarkroom, reads: Reads
) -> None:
    folder = tree_of(known, darkroom_path("2026/2026-10 walk/camera"))

    assert folder.path == CAMERA
    assert reads.asked == ["."]
    with pytest.raises(NoSuchFolder):
        tree_of(known, darkroom_path(f"{WALK}/Drone"))


def test_reading_again_counts_only_when_something_differs(
    known: KnownDarkroom, root: Path
) -> None:
    tree_of(known)
    version = known.version
    known.read()
    known.read(CAMERA)
    assert known.version == version

    write(root / CAMERA / "new.jpg")
    assert photos(known.read()) == 4

    assert known.version == version + 1
    assert photos(tree_of(known)) == 4


def test_one_folder_read_again_is_kept(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    tree_of(known)
    write(root / CAMERA / "new.jpg")
    write(root / PHONE / "unseen.jpg")

    assert photos(known.read(CAMERA)) == 3

    assert photos(tree_of(known)) == 4
    assert reads.asked == [".", CAMERA.as_posix()]


def test_a_folder_found_gone_leaves_what_is_known(
    known: KnownDarkroom, root: Path
) -> None:
    tree_of(known)
    shutil.rmtree(root / PHONE)

    with pytest.raises(NoSuchFolder):
        known.read(PHONE)

    with pytest.raises(NoSuchFolder):
        tree_of(known, PHONE)


def test_one_folder_read_when_nothing_is_known_keeps_nothing(
    known: KnownDarkroom, reads: Reads
) -> None:
    assert known.read(CAMERA).path == CAMERA
    assert known.version == 0

    tree_of(known)

    assert reads.asked == [CAMERA.as_posix(), "."]


def test_only_the_changed_folders_are_read_again(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    tree_of(known)
    write(root / PHONE / "unseen.jpg")
    write(root / CAMERA / "new.jpg")
    version = known.version

    known.update([CAMERA])

    assert photos(tree_of(known)) == 4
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
    tree_of(known)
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

    assert tree_of(known) == overview.folder(DARKROOM)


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
    tree_of(known)
    version = known.version
    away = root.with_name("away")
    root.rename(away)

    known.update([CAMERA])  # must not raise

    assert known.version > version
    away.rename(root)
    write(root / CAMERA / "new.jpg")
    assert photos(tree_of(known)) == 4


def test_an_update_never_raises_when_there_is_nothing_to_read_with(
    reads: Reads, overview: Overview
) -> None:
    refuse = False

    def check() -> None:
        if refuse:
            raise NotReady({"darkroom": "gone"})

    known = KnownDarkroom(reads, check, lambda: overview.actions)
    tree_of(known)
    refuse = True

    known.update([CAMERA])

    with pytest.raises(NotReady):
        known.known()
    refuse = False
    tree_of(known)
    assert reads.asked == [".", "."]


def test_forgetting_is_a_change_and_everything_is_read_again(
    known: KnownDarkroom, reads: Reads
) -> None:
    tree_of(known)
    known.forget()

    tree_of(known)

    assert (known.version, reads.asked) == (1, [".", "."])


def test_the_kept_tree_does_not_wait_for_a_reading(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    known.read()
    before = known.known().tree
    write(root / CAMERA / "new.jpg")
    held = reads.hold()
    reading = Asking(known.read)
    assert held.reached.wait(10)

    assert known.known().tree == before

    held.may_end.set()
    assert photos(reading.get()) == 4


@pytest.mark.parametrize("known_before", [False, True])
def test_a_folder_changed_during_a_reading_is_read_again_before_it_is_taken(
    known: KnownDarkroom, reads: Reads, root: Path, known_before: bool
) -> None:
    if known_before:
        tree_of(known)
    held = reads.hold()
    reading = Asking(known.read)
    assert held.reached.wait(10)
    write(root / CAMERA / "new.jpg")

    known.update([CAMERA])
    held.may_end.set()

    assert photos(reading.get()) == 4
    assert photos(tree_of(known)) == 4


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

    assert photos(tree_of(known)) == 4


def test_a_folder_read_during_a_reading_of_everything_stays_as_read(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    tree_of(known)
    held = reads.hold()
    reading = Asking(known.read)
    assert held.reached.wait(10)
    write(root / CAMERA / "new.jpg")

    known.read(CAMERA)
    held.may_end.set()

    assert photos(reading.get()) == 4
    assert photos(tree_of(known)) == 4


def test_an_older_reading_of_a_folder_never_lands_on_a_newer_one(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    tree_of(known)
    held = reads.hold(CAMERA)
    older = Asking(lambda: known.read(CAMERA))
    assert held.reached.wait(10)
    write(root / CAMERA / "new.jpg")

    newer = Asking(lambda: known.update([CAMERA]))
    assert newer.goes_on()  # it waits for the older one to be swapped in
    held.may_end.set()
    older.get()
    newer.get()

    assert photos(tree_of(known)) == 4


def test_a_reading_begun_before_forgetting_is_not_taken(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    held = reads.hold()
    reading = Asking(known.read)
    assert held.reached.wait(10)
    write(root / CAMERA / "new.jpg")

    known.forget()
    held.may_end.set()

    assert photos(reading.get()) == 4
    assert photos(tree_of(known)) == 4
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


def test_who_asks_for_what_is_known_during_a_reading_starts_no_other(
    known: KnownDarkroom, reads: Reads
) -> None:
    held = reads.hold()
    reading = Asking(known.read)
    assert held.reached.wait(10)

    asked = [known.known() for _ in range(8)]

    assert all(k.tree is None and k.reading for k in asked)
    held.may_end.set()
    reading.get()
    assert reads.asked == ["."]


def test_a_reading_that_fails_fails_for_all_who_wait_and_can_be_asked_again(
    known: KnownDarkroom, reads: Reads
) -> None:
    waiting = waiting_askers(known)
    reads.fail = NoSuchFolder(DARKROOM)
    held = reads.hold()
    first = Asking(known.read)
    assert held.reached.wait(10)
    others = [Asking(known.read), Asking(known.read)]
    for _ in others:
        assert waiting.acquire(timeout=10)
    held.may_end.set()

    for asker in (first, *others):
        with pytest.raises(NoSuchFolder):
            asker.get()
    assert reads.asked == [".", "."]  # one shared by those who came later
    reads.fail = None
    assert photos(tree_of(known)) == 3


def test_a_reading_cut_off_leaves_nobody_waiting(
    known: KnownDarkroom, reads: Reads
) -> None:
    waiting = waiting_askers(known)
    reads.fail = KeyboardInterrupt()
    held = reads.hold()
    first = Asking(known.read)
    assert held.reached.wait(10)
    second = Asking(known.read)
    assert waiting.acquire(timeout=10)
    reads.fail = None
    held.may_end.set()

    with pytest.raises(KeyboardInterrupt):
        first.get()
    assert photos(second.get()) == 3


def test_a_failed_reading_keeps_what_was_known(
    known: KnownDarkroom, root: Path
) -> None:
    before = tree_of(known)
    root.rename(root.with_name("away"))

    with pytest.raises(NoSuchFolder):
        known.read()

    assert tree_of(known) == before


# Reading in the background.


def settled(known: KnownDarkroom) -> KnownTree:
    """What is known once no reading or look is under way or waiting."""
    workers = [known._asked, *(area.worker for area in known._areas)]
    with known._state:
        assert known._state.wait_for(lambda: not any(w.busy for w in workers), 10)
        return known._snapshot()


def folder_at(known: KnownDarkroom, path: str) -> FolderView:
    with known._state:
        tree = known._snapshot().tree
    assert tree is not None
    return _at(tree, darkroom_path(path))


def test_a_refresh_answers_at_once_and_is_taken_in(
    known: KnownDarkroom, reads: Reads
) -> None:
    held = reads.hold()
    known.refresh()
    assert held.reached.wait(10)
    during = known.known()
    assert (during.tree, during.reading, during.problem) == (None, True, None)

    held.may_end.set()

    after = settled(known)
    assert after.tree is not None and photos(after.tree) == 3
    assert not after.reading
    assert after.version > during.version


def test_nothing_known_and_several_askers_start_one_reading(
    known: KnownDarkroom, reads: Reads
) -> None:
    held = reads.hold()
    asked = [Asking(known.known) for _ in range(8)]
    assert all(asker.get().reading for asker in asked)
    held.may_end.set()

    settled(known)
    assert reads.asked == ["."]


def test_refreshes_pile_up_into_one_begun_after_they_were_asked(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    held = reads.hold()
    known.refresh()
    assert held.reached.wait(10)
    write(root / CAMERA / "new.jpg")
    for _ in range(5):
        known.refresh()
    held.may_end.set()

    after = settled(known)

    assert after.tree is not None and photos(after.tree) == 4
    assert reads.asked == [".", "."]


def test_what_waits_for_a_folder_covers_what_waits_below_it(
    known: KnownDarkroom, reads: Reads
) -> None:
    known.read()
    held = reads.hold(PHONE)
    known.refresh(PHONE)
    assert held.reached.wait(10)
    known.refresh(CAMERA)
    known.refresh(darkroom_path(WALK))
    known.refresh(CAMERA)
    held.may_end.set()

    settled(known)
    assert reads.asked == [".", PHONE.as_posix(), WALK]


def test_a_refresh_that_finds_nothing_new_still_tells_of_its_end(
    known: KnownDarkroom, reads: Reads
) -> None:
    known.read()
    version = known.version

    known.refresh(CAMERA)

    after = settled(known)
    assert (after.version, after.reading) == (version + 1, False)
    assert reads.asked == [".", CAMERA.as_posix()]


def test_a_darkroom_away_keeps_what_was_known_and_comes_back(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    before = tree_of(known)
    root.rename(root.with_name("away"))

    known.refresh()

    away = settled(known)
    assert away.tree is not None and photos(away.tree) == photos(before)
    assert away.problem and not away.reading
    asked = len(reads.asked)
    assert not known.known().reading  # a problem stands: nothing is retried

    assert len(reads.asked) == asked
    root.with_name("away").rename(root)
    known.refresh()
    assert settled(known).problem is None


def test_a_failed_first_reading_is_told_and_not_repeated(
    known: KnownDarkroom, reads: Reads
) -> None:
    reads.fail = OSError("the drive is asleep")
    known.known()
    failed = settled(known)

    assert (failed.tree, failed.problem) == (None, "the drive is asleep")
    assert known.known().problem == "the drive is asleep"
    assert reads.asked == ["."]
    reads.fail = None
    known.refresh()
    assert settled(known).tree is not None


def test_a_batch_read_again_after_a_failed_reading_ends_the_problem(
    known: KnownDarkroom, root: Path
) -> None:
    known.refresh()
    settled(known)
    root.rename(root.with_name("away"))
    known.refresh()
    assert settled(known).problem

    root.with_name("away").rename(root)
    known.refresh(DarkroomPath(CAMERA.parent))

    assert settled(known).problem is None


def test_a_refresh_with_nothing_to_read_with_is_told_as_the_problem(
    reads: Reads, overview: Overview
) -> None:
    def refused() -> None:
        raise NotReady({"darkroom": "not a folder"})

    known = KnownDarkroom(reads, check=refused, actions=lambda: overview.actions)

    known.refresh()

    assert settled(known).problem == str(NotReady({"darkroom": "not a folder"}))
    assert reads.asked == []


@pytest.mark.parametrize("path", [DARKROOM, CAMERA])
def test_a_change_does_not_wait_for_a_refresh_and_is_not_undone_by_it(
    known: KnownDarkroom, reads: Reads, root: Path, path: DarkroomPath
) -> None:
    known.read()
    held = reads.hold(path)
    known.refresh(path)
    assert held.reached.wait(10)
    write(root / CAMERA / "new.jpg")

    Asking(lambda: known.update((CAMERA,))).get()

    assert photos(known.known().tree) == 4  # ty: ignore[invalid-argument-type]
    held.may_end.set()
    assert photos(settled(known).tree) == 4  # ty: ignore[invalid-argument-type]


def test_reading_everything_after_a_change_waits_for_no_refresh(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    known.read()
    held = reads.hold()
    known.refresh()
    assert held.reached.wait(10)
    write(root / CAMERA / "new.jpg")

    Asking(known.reread).get()

    assert photos(tree_of(known)) == 4
    held.may_end.set()
    assert photos(settled(known).tree) == 4  # ty: ignore[invalid-argument-type]


def test_a_refresh_does_not_wait_for_a_change(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    known.read()
    held = reads.hold(CAMERA)
    updating = Asking(lambda: known.update((CAMERA,)))
    assert held.reached.wait(10)
    write(root / PHONE / "new.jpg")

    known.refresh(PHONE)  # returns while the change is under way

    held.may_end.set()
    updating.get()
    assert photos(settled(known).tree) == 4  # ty: ignore[invalid-argument-type]


def test_a_refresh_of_a_batch_that_is_gone_reads_what_is_above(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    known.read()
    shutil.rmtree(root / WALK)

    known.refresh(darkroom_path(WALK))

    after = settled(known)
    assert after.tree is not None and photos(after.tree) == 0
    assert after.problem is None


def test_a_refresh_begun_before_forgetting_is_not_taken(
    known: KnownDarkroom, reads: Reads, root: Path
) -> None:
    known.read()
    held = reads.hold(CAMERA)
    known.refresh(CAMERA)
    assert held.reached.wait(10)

    known.forget()
    write(root / CAMERA / "new.jpg")
    held.may_end.set()

    after = settled(known)
    assert after.tree is None or photos(after.tree) == 4


def test_closing_waits_for_no_reading_and_starts_none(
    known: KnownDarkroom, reads: Reads
) -> None:
    held = reads.hold()
    known.refresh()
    assert held.reached.wait(10)
    known.refresh()

    Asking(known.close).get()
    known.refresh()

    held.may_end.set()
    settled(known)
    assert reads.asked == ["."]


def test_reading_at_once_starts_no_thread(overview: Overview, reads: Reads) -> None:
    looks = Looks(), Looks()
    known = with_areas(reads, overview, *looks)

    known.read()
    known.read(CAMERA)

    assert known._asked._thread is None
    assert all(area.worker._thread is None for area in known._areas)


def test_the_depth_asked_for(known: KnownDarkroom) -> None:
    known.read()

    alone = known.known(depth=0).tree
    batch = known.known(darkroom_path(WALK), depth=1).tree

    assert alone is not None and batch is not None
    assert (alone.children, alone.child_count, photos(alone)) == ((), 1, 3)
    assert [c.name for c in batch.children] == ["Camera", "Phone"]
    camera = batch.children[0]
    assert (camera.children, camera.child_count) == ((), 1)


# Albums and archive folders.

LAKE = "2026/2026-11 Lake"
NOT_YET = AreaFolder()
YES = AreaFolder(True)
NO = AreaFolder(False)


class Looks:
    """One area: it has what ``there`` holds, and can be held."""

    def __init__(self) -> None:
        self.there: set[str] = set()
        self.asked: list[list[str]] = []
        self.fail: Exception | None = None
        self._held: list[Held] = []

    def hold(self) -> Held:
        held = Held()
        self._held.append(held)
        return held

    def __call__(
        self, folders: Sequence[DarkroomPath]
    ) -> dict[DarkroomPath, AreaFolder]:
        self.asked.append(sorted(path.as_posix() for path in folders))
        found = {p: AreaFolder(p.as_posix() in self.there) for p in folders}
        held, fail = (self._held.pop(0) if self._held else None), self.fail
        if held:
            held.reached.set()
            assert held.may_end.wait(10)
        if fail:
            raise fail
        return found


def with_areas(
    reads: Reads,
    overview: Overview,
    albums: Looks,
    archived: Looks,
    check: Callable[[], object] = lambda: None,
) -> KnownDarkroom:
    return KnownDarkroom(
        reads,
        check=check,
        actions=lambda: overview.actions,
        albums=albums,
        archive_folders=archived,
    )


class Areas:
    """A known darkroom of two batches, and its two areas."""

    def __init__(self, root: Path, reads: Reads, overview: Overview) -> None:
        write(root / LAKE / "Camera" / "l.jpg")
        self.albums, self.archived = Looks(), Looks()
        self.settings_changed = False
        self.known = with_areas(
            reads, overview, self.albums, self.archived, self._check
        )

    def _check(self) -> None:
        if self.settings_changed:
            self.settings_changed = False
            self.known.forget()

    def album(self, batch: str = WALK) -> AreaFolder | None:
        return folder_at(self.known, batch).album

    def archive_folder(self, path: str = WALK) -> AreaFolder | None:
        return folder_at(self.known, path).archive_folder


@pytest.fixture
def areas(root: Path, reads: Reads, overview: Overview) -> Areas:
    return Areas(root, reads, overview)


def test_every_batch_is_looked_for_after_a_reading_of_everything(
    areas: Areas,
) -> None:
    areas.albums.there = {WALK}
    areas.archived.there = {PHONE.as_posix()}
    held = areas.albums.hold()
    areas.known.refresh()
    assert held.reached.wait(10)
    assert areas.album() == NOT_YET

    held.may_end.set()
    settled(areas.known)

    assert (areas.album(), areas.album(LAKE)) == (YES, NO)
    assert areas.archive_folder(PHONE.as_posix()) == YES
    assert areas.archive_folder(CAMERA.as_posix()) == NO
    assert areas.albums.asked == [[WALK, LAKE]]
    assert areas.archived.asked == [
        sorted([WALK, CAMERA.as_posix(), PHONE.as_posix(), LAKE, f"{LAKE}/Camera"])
    ]
    # Only what a question makes sense of is answered.
    assert folder_at(areas.known, "2026").album is None
    assert folder_at(areas.known, CAMERA.as_posix()).album is None


def test_an_area_that_hangs_holds_up_nothing_else(areas: Areas, root: Path) -> None:
    held = areas.albums.hold()
    areas.known.refresh()
    assert held.reached.wait(10)
    known = areas.known
    known.wait_for(
        lambda k: not k.reading and folder_at(known, WALK).archive_folder == NO, 10
    )

    write(root / CAMERA / "new.jpg")
    known.update((CAMERA,))
    known.refresh(PHONE)
    after = known.wait_for(lambda k: not k.reading, 10)

    assert after.tree is not None and photos(after.tree) == 5
    assert areas.album() == NOT_YET and areas.archive_folder() == NO
    Asking(known.close).get()
    held.may_end.set()


def test_what_is_asked_of_a_slow_area_is_asked_together(areas: Areas) -> None:
    areas.known.refresh()
    settled(areas.known)
    held = areas.albums.hold()
    areas.known.refresh(darkroom_path(WALK))
    assert held.reached.wait(10)
    for path in (WALK, LAKE, WALK):
        areas.known.refresh(darkroom_path(path))
        areas.known.wait_for(lambda k: not k.reading, 10)
    held.may_end.set()

    settled(areas.known)

    assert areas.albums.asked == [[WALK, LAKE], [WALK], [WALK, LAKE]]


def test_only_the_batches_read_again_are_looked_for_again(areas: Areas) -> None:
    areas.known.refresh()
    settled(areas.known)
    areas.albums.there = {WALK, LAKE}
    held = areas.albums.hold()

    areas.known.refresh(CAMERA)
    assert held.reached.wait(10)
    assert areas.album() == NO  # the old answer stays until there is a new one
    held.may_end.set()
    settled(areas.known)

    assert (areas.album(), areas.album(LAKE)) == (YES, NO)
    assert areas.albums.asked[-1] == [WALK]
    areas.known.update((darkroom_path(LAKE),))
    settled(areas.known)
    assert areas.album(LAKE) == YES


def test_the_version_grows_when_an_answer_differs(areas: Areas) -> None:
    areas.known.refresh()
    version = settled(areas.known).version

    areas.known.update((CAMERA,))
    assert settled(areas.known).version == version

    areas.albums.there = {WALK}
    areas.known.update((CAMERA,))
    assert settled(areas.known).version == version + 1


def test_an_answer_for_a_batch_renamed_away_is_never_shown(
    areas: Areas, root: Path
) -> None:
    areas.albums.there = {WALK}
    held = areas.albums.hold()
    areas.known.refresh()
    assert held.reached.wait(10)
    hike = "2026/2026-10 Hike"
    (root / WALK).rename(root / hike)
    areas.known.update((darkroom_path(WALK), darkroom_path(hike)))
    later = areas.albums.hold()
    held.may_end.set()
    assert later.reached.wait(10)

    assert areas.album(hike) == NOT_YET
    later.may_end.set()
    settled(areas.known)

    assert areas.album(hike) == NO
    assert areas.albums.asked[-1] == [hike]


def test_a_batch_that_appears_as_a_folder_above_is_read_is_looked_for(
    areas: Areas, root: Path
) -> None:
    areas.known.refresh()
    settled(areas.known)
    hike = "2026/2026-10 Hike"
    (root / WALK).rename(root / hike)
    areas.albums.there = {hike}

    areas.known.refresh(darkroom_path(WALK))
    settled(areas.known)

    assert areas.album(hike) == YES


@pytest.mark.parametrize("noticed", ["at once", "by the look"])
def test_an_answer_found_under_other_settings_is_never_shown(
    areas: Areas, noticed: str
) -> None:
    areas.albums.there = {WALK}
    held = areas.albums.hold()
    areas.known.refresh()
    assert held.reached.wait(10)

    areas.albums.there = set()
    if noticed == "at once":
        areas.known.forget()
    else:
        areas.settings_changed = True
    held.may_end.set()
    settled(areas.known)

    areas.known.read()
    assert areas.album() == NOT_YET


def test_a_look_that_fails_is_unknown_with_the_reason(areas: Areas) -> None:
    areas.albums.fail = OSError("gone")

    areas.known.refresh()
    settled(areas.known)

    assert areas.album() == AreaFolder(None, "it could not be looked for: gone")
    assert areas.archive_folder() == NO
    areas.albums.fail = None
    areas.known.refresh()
    settled(areas.known)
    assert areas.album() == NO


def test_a_look_refused_keeps_the_answers(areas: Areas) -> None:
    areas.known.refresh()
    settled(areas.known)
    areas.albums.fail = NotReady({"showroom": "not set"})

    areas.known.refresh()
    settled(areas.known)

    assert areas.album() == NO


# One device's view.


def test_a_device_sees_its_folder_and_which_devices_there_are(
    reads: Reads, overview: Overview
) -> None:
    known = KnownDarkroom(
        reads,
        check=lambda: None,
        actions=lambda: overview.actions,
        devices=lambda: ("Drone",),
    )
    known.read()

    view = known.known(device="camera")

    assert view.tree is not None
    (year,) = view.tree.children
    assert [c.path for c in year.children] == [CAMERA]
    assert year.children[0].batch is not None
    assert year.children[0].batch.archive_folder is not None
    assert view.devices == ("Drone", "Camera", "Phone")
    assert (view.found, view.hidden) == (1, 0)

    nobody = known.known(device="Drone")
    assert nobody.tree is not None
    assert nobody.tree.children == ()
    assert (nobody.found, nobody.hidden) == (0, 1)
    assert nobody.devices == view.devices

    alone = known.known(device="Camera", depth=0).tree
    assert alone is not None
    assert alone.children == ()
    with pytest.raises(NoSuchFolder):
        known.known(PHONE, "Camera")


def test_without_a_device_nothing_is_counted(known: KnownDarkroom) -> None:
    known.read()
    view = known.known()
    assert (view.found, view.hidden) == (0, 0)
    assert view.devices == ("Camera", "Phone")


# Folders that cannot be read any more.


def test_what_was_known_stays_marked_until_it_can_be_read_again(
    known: KnownDarkroom, root: Path, unlistable: set[Path]
) -> None:
    known.read()
    before = known.known()
    assert before.tree is not None
    unlistable.add(root / WALK)

    known.read()
    marked = known.known()

    walk = folder_at(known, WALK)
    assert walk.problem == "no permission"
    assert walk.total == _at(before.tree, darkroom_path(WALK)).total
    assert [c.name for c in walk.children] == ["Camera", "Phone"]
    assert marked.version > before.version
    known.read()
    assert known.known().version == marked.version  # nothing new

    unlistable.clear()
    known.read()
    assert known.known().tree == before.tree


def test_a_folder_swapped_in_remembers_too(
    known: KnownDarkroom, root: Path, unlistable: set[Path]
) -> None:
    known.read()
    total = folder_at(known, CAMERA.as_posix()).total
    unlistable.add(root / CAMERA)

    known.update([CAMERA])

    camera = folder_at(known, CAMERA.as_posix())
    assert (camera.problem, camera.total) == ("no permission", total)
    assert folder_at(known, "2026").unread == camera.unread


def test_a_darkroom_that_cannot_be_read_keeps_everything_and_is_named(
    known: KnownDarkroom, root: Path, unlistable: set[Path]
) -> None:
    known.read()
    before = known.known()
    unlistable.add(root)

    known.refresh()
    after = settled(known)

    assert after.tree == before.tree
    assert after.problem == (
        f"the darkroom folder {root} cannot be read: no permission"
    )
