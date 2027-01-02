"""Archiving: carrying a batch, a device's folder in it, or a folder in that,
into the archive for good.

A whole batch is the folders of all its devices and its project folders; one of
those can go on its own too. What is in the batch but in none of them has no
place in the archive: it is left alone, with a reason.

Every file under a folder goes to the same place below the folder's archive
path, merging into folders already there. The archive holds source material
and only grows: a name it already holds, ignoring letter case, is a clash and
is never replaced; a file in the archive where one of our folders must go is a
blocker, holding back every file below it. A clash is never replaced, so the
agreement to archive the rest holds no size or date of the two files: nothing
that happens to them can lose one (a clash that turns into the same content
changes the plan). A name it holds with the same content is already there (an
earlier run was interrupted) and the run removes our copy. After the move, the
folders left empty in the darkroom are removed: those archived, then the batch
and the year, if nothing at all is left in them. Another folder of the batch is
never touched, not even an empty one; when one device's or project folder is
archived, the preview and the report name those others as ``staying``. That is
said, not agreed to: it is no part of the fingerprint.

Promises: ``plan`` changes nothing and creates no folder in the archive; it
refuses a path that is not a batch or in one (``NotABatch``,
``NotADeviceFolder``) or an unreachable archive (``AreaUnreachable``). Its
``do`` carries out exactly that plan, and raises ``StoppedOnClashes`` before
changing anything when the plan has clashes or blockers and the choice is
``STOP``. A report's counts add up to the preview's files.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from photo_darkroom_manager.core.domain.archive import Archive
from photo_darkroom_manager.core.domain.changes import (
    Archive as ArchiveChange,
)
from photo_darkroom_manager.core.domain.darkroom import (
    BatchPart,
    Darkroom,
    is_publish_name,
)
from photo_darkroom_manager.core.domain.darkroom_path import DarkroomPath
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint, fingerprint
from photo_darkroom_manager.core.domain.folder_view import FolderKind
from photo_darkroom_manager.core.domain.move import Move
from photo_darkroom_manager.core.domain.no_device import without_device
from photo_darkroom_manager.core.domain.runs import (
    Failure,
    LeftAlone,
    OnClash,
    Outcome,
    Planned,
    RunWatch,
    StoppedOnClashes,
    outcome_of,
)
from photo_darkroom_manager.core.domain.settings import (
    require_apart_from_darkroom,
    require_reachable,
)
from photo_darkroom_manager.core.domain.unreadable import refusing_unreadable
from photo_darkroom_manager.core.filesystem.content import same_content
from photo_darkroom_manager.core.filesystem.names import find_same_name, name_key
from photo_darkroom_manager.core.ports.file_transfer import (
    FileTransfer,
    TransferResult,
)
from photo_darkroom_manager.core.ports.run_log import RunLog, RunLogger

__all__ = [
    "ArchiveBlocker",
    "ArchiveClash",
    "ArchivePlan",
    "ArchivePreview",
    "ArchiveReport",
    "Archiving",
]


@dataclass(frozen=True)
class ArchiveClash:
    """A file whose name the archive already holds, with other content.

    Args:
        file: Ours, in the darkroom; it stays there.
        taken_by: What the archive holds under that name, a full path.
    """

    file: DarkroomPath
    taken_by: Path


@dataclass(frozen=True)
class ArchiveBlocker:
    """A file in the archive where one of our folders must go.

    Args:
        archive_file: The file in the way, a full path.
        holds_back: How many of our files it keeps out of the archive.
    """

    archive_file: Path
    holds_back: int


@dataclass(frozen=True)
class ArchivePlan:
    """The work of archiving a folder, file by file; never leaves the core.

    Args:
        path: The folder archived, in the darkroom.
        parts: What of it is archived: a batch's device and project folders,
            else the folder itself. A run empties and removes these only.
        archive_path: Where it goes, a full path.
        moves: Files whose place in the archive is free, subfolders kept;
            without the clashing and the blocked ones.
        already_there: Files the archive holds with the same content.
        clashes: Files whose name the archive holds with other content.
        blockers: Files in the archive where our folders must go.
        left_alone: What is in the batch but has no device.
    """

    path: DarkroomPath
    parts: tuple[BatchPart, ...]
    archive_path: Path
    moves: tuple[Move, ...] = ()
    already_there: tuple[Move, ...] = ()
    clashes: tuple[ArchiveClash, ...] = ()
    blockers: tuple[ArchiveBlocker, ...] = ()
    left_alone: tuple[LeftAlone, ...] = ()


@dataclass(frozen=True)
class ArchivePreview:
    """What archiving a folder will do, for the user to agree to.

    Args:
        path: The folder, in the darkroom.
        devices: The devices whose files are archived.
        project_folders: The project folders whose files are, by name.
        archive_path: Where it goes, a full path.
        files: Files to archive, their place being free.
        already_there: Files the archive holds with the same content: an
            interrupted earlier run; the run removes our copies.
        clashes: Files whose name the archive holds; they stay.
        blockers: Files in the archive where our folders must go, each with
            how many files it holds back; those stay too.
        left_alone: What is in the batch but has no device; it stays, and
            so does the batch.
        from_publish: How many of ``files`` and ``already_there`` are in a
            device's ``PUBLISH``: exports that go to the archive, not to the
            showroom.
        staying: When one device's or project folder is archived, the names of
            the others in its batch, devices first; empty otherwise.
        fingerprint: The plan's; a job needs it back.
        needs_confirmation: True when anything would move.
    """

    path: DarkroomPath
    devices: tuple[str, ...]
    project_folders: tuple[str, ...]
    archive_path: Path
    files: int
    already_there: int
    clashes: tuple[ArchiveClash, ...]
    blockers: tuple[ArchiveBlocker, ...]
    left_alone: tuple[LeftAlone, ...]
    from_publish: int
    staying: tuple[str, ...]
    fingerprint: Fingerprint
    needs_confirmation: bool


@dataclass(frozen=True)
class ArchiveReport:
    """What an archive run did.

    Args:
        path: The folder, in the darkroom.
        archive_path: Where it went, a full path.
        archived: Files now in the archive, the already-there included.
        failed: Files that could not be moved, with why; each stays.
        skipped: Clashing and blocked files, left where they are.
        not_reached: Files the run did not get to.
        outcome: How the run ended.
        left_alone: What the preview left alone, again.
        staying: What the preview said stays, again.
        kept_folders: Folders emptied but not removed, held open elsewhere.
        log: This run's record; ``None`` when nothing ran.
        changed: The folders to read again: the nearest one above the folder
            that is still there.
    """

    path: DarkroomPath
    archive_path: Path
    archived: int
    failed: tuple[Failure, ...]
    skipped: int
    not_reached: int
    outcome: Outcome
    left_alone: tuple[LeftAlone, ...]
    staying: tuple[str, ...]
    kept_folders: tuple[Path, ...]
    log: Path | None
    changed: tuple[DarkroomPath, ...]


class Archiving:
    """Archives batches, device folders, or folders in them, of one darkroom
    into one archive.

    Args:
        darkroom: The darkroom, to recognise device folders and name files.
        archive: The archive, its layout and its root.
        transfer: Moves the files and removes the folders left empty.
        run_log: Opens each run's record.
    """

    def __init__(
        self,
        darkroom: Darkroom,
        archive: Archive,
        transfer: FileTransfer,
        run_log: RunLog,
    ) -> None:
        self.darkroom = darkroom
        self.archive = archive
        self.transfer = transfer
        self.run_log = run_log

    @refusing_unreadable()
    def plan(
        self, change: ArchiveChange, cancelled: Callable[[], bool] = lambda: False
    ) -> Planned[ArchivePreview, ArchiveReport]:
        """What *change* would do; nothing changes.

        Args:
            change: What to archive.
            cancelled: True once planning is to stop.

        Raises:
            NotADeviceFolder, NotABatch: The path is not a batch, a device
                folder or a folder in one.
            NoSuchFolder: There is no folder at it.
            AreaUnreachable: The archive is not reachable.
            Unreadable: The folder, a folder below it or one of the archive
                cannot be read, or a file that must be compared.
            ComparisonStopped: *cancelled* said so.

        Carrying it out raises ``StoppedOnClashes``, or ``OSError`` when the
        folder cannot be read or the run log created.
        """
        plan = self._plan(change.path, cancelled)
        devices, project_folders = self._told_apart(plan)
        other_devices, other_projects = self.darkroom.beside(plan.path)
        staying = other_devices + other_projects
        preview = ArchivePreview(
            path=plan.path,
            devices=devices,
            project_folders=project_folders,
            archive_path=plan.archive_path,
            files=len(plan.moves),
            already_there=len(plan.already_there),
            clashes=plan.clashes,
            blockers=plan.blockers,
            left_alone=plan.left_alone,
            from_publish=self._count_from_publish(plan),
            staying=staying,
            fingerprint=fingerprint(plan),
            needs_confirmation=bool(plan.moves or plan.already_there),
        )
        return Planned(
            preview,
            lambda on_clash, watch: self._do(plan, staying, on_clash, watch),
        )

    def _do(
        self,
        plan: ArchivePlan,
        staying: tuple[str, ...],
        on_clash: OnClash,
        watch: RunWatch,
    ) -> ArchiveReport:
        if (plan.clashes or plan.blockers) and on_clash is OnClash.STOP:
            raise StoppedOnClashes(plan.path)
        moves = plan.moves + plan.already_there
        if not moves:
            return self._report(plan, staying, TransferResult())
        with self.run_log.start(ArchiveChange.action, plan.path) as run_log:
            run_log.info(
                "archive_started",
                archive=str(plan.archive_path),
                files=len(plan.moves),
                already_there=len(plan.already_there),
                clashes=len(plan.clashes),
                blocked=sum(b.holds_back for b in plan.blockers),
                choice=on_clash.name,
            )
            for clash in plan.clashes:
                run_log.info(
                    "step_skipped",
                    reason="taken in the archive",
                    source=str(self.darkroom.on_disk(clash.file)),
                    target=str(clash.taken_by),
                )
            for blocker in plan.blockers:
                run_log.info(
                    "blocked",
                    archive_file=str(blocker.archive_file),
                    holds_back=blocker.holds_back,
                )
            result = self.transfer.run(moves, watch, run_log)
            kept = self._remove_emptied(plan, run_log)
            run_log.info(
                "archive_finished",
                moved=len(result.moved),
                failed=len(result.failed),
                not_reached=len(result.not_reached),
                kept_folders=len(kept),
            )
        return self._report(plan, staying, result, kept=tuple(kept), log=run_log.path)

    def _told_apart(self, plan: ArchivePlan) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """The names of the devices and of the project folders *plan* archives."""
        names: dict[FolderKind, list[str]] = {
            FolderKind.DEVICE: [],
            FolderKind.PROJECT: [],
        }
        for part in plan.parts:
            name = part.inside.parts[0]
            names[self.darkroom.kind_of_child(FolderKind.BATCH, name)].append(name)
        return tuple(names[FolderKind.DEVICE]), tuple(names[FolderKind.PROJECT])

    def _count_from_publish(self, plan: ArchivePlan) -> int:
        devices, _ = self._told_apart(plan)
        count = 0
        for move in plan.moves + plan.already_there:
            _year, _batch, name, *below = move.source.relative_to(
                self.darkroom.root
            ).parts
            count += len(below) > 1 and is_publish_name(below[0]) and name in devices
        return count

    def _remove_emptied(self, plan: ArchivePlan, run_log: RunLogger) -> list[Path]:
        """Remove what the run emptied; the empty folders that had to stay."""
        kept: list[Path] = []
        for part in plan.parts:
            kept += self.transfer.remove_empty_folders(self._on_disk(part), run_log)
        batch = self.darkroom.on_disk(DarkroomPath(PurePosixPath(*plan.path.parts[:2])))
        for above in (batch, batch.parent):
            # Asked first, as the transfer would also remove empty folders in
            # it, and those are not ours to remove.
            if not _holds_nothing(above):
                break
            kept += self.transfer.remove_empty_folders(above, run_log)
        return kept

    def _plan(self, path: DarkroomPath, cancelled: Callable[[], bool]) -> ArchivePlan:
        path = self.darkroom.spelled_as_on_disk(path)
        is_batch = len(path.parts) <= 2
        if is_batch:
            batch = self.darkroom.batch_at(path)
            self.darkroom.require_folder(path)
            parts = self.darkroom.parts_at(path)
            archive_path = self.archive.path_for_batch(batch)
        else:
            parts = (self.darkroom.part_at(path),)
            self.darkroom.require_folder(path)
            archive_path = self.archive.path_for(parts[0])
        require_reachable("archive", self.archive.root)
        require_apart_from_darkroom("archive", self.archive.root, self.darkroom.root)
        planner = _Planner(self.darkroom, self.archive.root, cancelled)
        for part in parts:
            source = self._on_disk(part)
            place = self.archive.path_for(part).relative_to(self.archive.root)
            for leaf in _leaves(source):
                planner.place(leaf, place.parts + leaf.relative_to(source).parts)
        return ArchivePlan(
            path=path,
            parts=parts,
            archive_path=archive_path,
            moves=tuple(planner.moves),
            already_there=tuple(planner.already_there),
            clashes=tuple(planner.clashes),
            blockers=tuple(
                ArchiveBlocker(file, count) for file, count in planner.blocked.items()
            ),
            left_alone=tuple(without_device(self.darkroom, path)) if is_batch else (),
        )

    def _on_disk(self, part: BatchPart) -> Path:
        batch = self.darkroom.path_for(part.batch)
        return self.darkroom.on_disk(DarkroomPath(batch / part.inside))

    def _nearest_above(self, path: DarkroomPath) -> DarkroomPath:
        """The nearest folder above *path* that is still there."""
        above = DarkroomPath(path.parent)
        while above.parts and not self.darkroom.on_disk(above).is_dir():
            above = DarkroomPath(above.parent)
        return above

    def _report(
        self,
        plan: ArchivePlan,
        staying: tuple[str, ...],
        result: TransferResult,
        *,
        kept: tuple[Path, ...] = (),
        log: Path | None = None,
    ) -> ArchiveReport:
        held_back = len(plan.clashes) + sum(b.holds_back for b in plan.blockers)
        not_reached = len(result.not_reached)
        id_of = self.darkroom.id_finder()
        return ArchiveReport(
            path=plan.path,
            archive_path=plan.archive_path,
            archived=len(result.moved),
            failed=tuple(
                Failure(id_of(f.move.source), f.reason) for f in result.failed
            ),
            skipped=held_back,
            not_reached=not_reached,
            outcome=outcome_of(
                cancelled=result.cancelled,
                not_reached=not_reached,
                failed=len(result.failed),
            ),
            left_alone=plan.left_alone,
            staying=staying,
            kept_folders=kept,
            log=log,
            changed=(self._nearest_above(plan.path),),
        )


def _holds_nothing(folder: Path) -> bool:
    """True for an empty folder, but not for a link to one: it is not ours."""
    try:
        linked = folder.is_symlink() or folder.is_junction()
        return not linked and not any(folder.iterdir())
    except OSError:
        return False


def _leaves(folder: Path) -> list[Path]:
    """Every file under *folder*, sorted; a link counts as a file.

    Raises:
        OSError: *folder*, or a folder below it, cannot be listed.
    """
    found: list[Path] = []
    for entry in sorted(folder.iterdir()):
        if entry.is_dir() and not entry.is_symlink():
            found += _leaves(entry)
        else:
            found.append(entry)
    return found


class _Planner:
    """Places files in the archive; one for each plan."""

    def __init__(
        self, darkroom: Darkroom, root: Path, cancelled: Callable[[], bool]
    ) -> None:
        self._id_of = darkroom.id_finder()
        self.root = root
        self._cancelled = cancelled
        self.moves: list[Move] = []
        self.already_there: list[Move] = []
        self.clashes: list[ArchiveClash] = []
        self.blocked: dict[Path, int] = {}
        self._listings: dict[Path, dict[str, list[str]]] = {}

    def place(self, leaf: Path, parts: tuple[str, ...]) -> None:
        """Plan *leaf*, going to *parts* below the archive's root."""
        folder = self.root
        for i, part in enumerate(parts):
            there = self._find(folder, part)
            if there is None:
                self.moves.append(Move(leaf, folder.joinpath(*parts[i:])))
                return
            last = i == len(parts) - 1
            if not last and not there.is_dir():
                self.blocked[there] = self.blocked.get(there, 0) + 1
                return
            folder = there
        if folder.is_file() and same_content(leaf, folder, self._cancelled):
            self.already_there.append(Move(leaf, folder))
        else:
            self.clashes.append(ArchiveClash(self._id_of(leaf), folder))

    def _find(self, folder: Path, name: str) -> Path | None:
        """The entry of *folder* with the same name as *name*, as on disk."""
        if folder not in self._listings:
            by_key: dict[str, list[str]] = {}
            try:
                for entry in folder.iterdir():
                    by_key.setdefault(name_key(entry.name), []).append(entry.name)
            except FileNotFoundError:
                by_key = {}
            self._listings[folder] = by_key
        candidates = self._listings[folder].get(name_key(name), [])
        found = find_same_name(candidates, name)
        return folder / found if found is not None else None
