"""FileTransfer done by the app itself: copy, check, swap in, remove.

On one drive a move is one atomic rename. Across drives (a NAS) the file
is copied to a hidden temporary file next to its target, checked against
the source's size, swapped in by a rename, and only then is the source
removed. The temporary file is named ``.NAME.partial-<run id>``: a leading
dot and no image extension, so photo indexers and backups skip it.

Promises: a file never appears half-written at its target; an identical
target means an interrupted move, finished by removing the source; any
other target taken since the preview is a Failure, never an overwrite
(unless Move.replace); a replace only while the target has the size and date
in Move.replacing, looked at just before the swap, and never of a read-only
file; stops only between files (Phase 9, F4). Before
writing into a folder, temporary files an interrupted run left there are
removed and recorded; this is safe because changing runs never overlap.
"""

from __future__ import annotations

import errno
import os
import re
import shutil
import stat
import time
import uuid
from collections.abc import Sequence
from enum import Enum
from pathlib import Path

import structlog

from photo_darkroom_manager.core.domain.move import Move
from photo_darkroom_manager.core.filesystem import folders
from photo_darkroom_manager.core.filesystem.content import (
    SizeAndDate,
    same_content,
    size_and_date,
)
from photo_darkroom_manager.core.ports.file_transfer import (
    RunWatch,
    TransferFailure,
    TransferResult,
)
from photo_darkroom_manager.core.ports.run_log import RunLogger

__all__ = ["PARTIAL_MARK", "BuiltinTransfer", "CopyMismatchError", "partial_path"]

log = structlog.get_logger(__name__)

PARTIAL_MARK = ".partial-"
"""Between a temporary file's target name and its run id."""

_LEFTOVER = re.compile(r"\..+(\.partial-[0-9a-f]+|\.darkroom-partial)")
"""A temporary file of any run; ``.darkroom-partial`` is the name used
before this adapter existed."""

_RENAME_ATTEMPTS = 5
_RENAME_PAUSE_S = 0.2
_WINERROR_NOT_SAME_DEVICE = 17


class CopyMismatchError(OSError):
    """A copy to another drive does not have the size of its source."""

    def __init__(self, source_size: int, copy_size: int) -> None:
        super().__init__(
            f"copy has {copy_size} bytes, source has {source_size}; source kept"
        )


class _TargetTaken(FileExistsError):
    """The target holds another file and the move may not replace it."""

    def __init__(self, target: Path) -> None:
        super().__init__(errno.EEXIST, "target already exists", str(target))


class _NotReplaced(OSError):
    """The file at the target is not one this move may replace."""


class _Outcome(Enum):
    MOVED = "moved"
    REPLACED = "replaced"
    ALREADY_THERE = "already_there"


class BuiltinTransfer:
    """Moves files with the operating system's own calls; holds no state."""

    def run(
        self, moves: Sequence[Move], watch: RunWatch, run_log: RunLogger
    ) -> TransferResult:
        """Make *moves* in order; see the module's promises."""
        run_id = uuid.uuid4().hex[:8]
        cleaned: set[Path] = set()
        moved: list[Move] = []
        replaced: list[Move] = []
        failed: list[TransferFailure] = []
        failed_sources: set[Path] = set()
        total = len(moves)
        for index, move in enumerate(moves):
            if watch.cancelled():
                watch.progress(index, total, None)
                run_log.info("transfer_cancelled", not_reached=total - index)
                return TransferResult(
                    moved, replaced, failed, list(moves[index:]), cancelled=True
                )
            watch.progress(index, total, move.source)
            fields = {"source": str(move.source), "target": str(move.target)}
            reason = _waited_in_vain(move, failed_sources)
            if reason is None:
                try:
                    outcome = _make(move, run_id, cleaned, run_log)
                except OSError as error:
                    reason = _reason(error)
            if reason is not None:
                failed.append(TransferFailure(move, reason))
                failed_sources.add(move.source)
                run_log.warning("step_failed", reason=reason, **fields)
            else:
                if outcome is _Outcome.REPLACED:
                    replaced.append(move)
                    run_log.info("step_done", replaced=True, **fields)
                elif outcome is _Outcome.ALREADY_THERE:
                    moved.append(move)
                    run_log.info("step_done", already_there=True, **fields)
                else:
                    moved.append(move)
                    run_log.info("step_done", **fields)
        watch.progress(total, total, None)
        return TransferResult(moved, replaced, failed)

    def remove_empty_folders(self, under: Path, run_log: RunLogger) -> list[Path]:
        """Remove empty folders under *under*, bottom-up, then *under* itself.

        Returns:
            The empty folders that could not be removed.
        """
        if not under.is_dir():
            return []
        kept: list[Path] = []
        for root, dirs, _files in under.walk(top_down=False):
            for name in dirs:
                _remove_if_empty(root / name, kept, run_log)
        _remove_if_empty(under, kept, run_log)
        return kept


def partial_path(target: Path, run_id: str) -> Path:
    """The hidden temporary file a copy to *target* is written to first."""
    return target.with_name(f".{target.name}{PARTIAL_MARK}{run_id}")


def _waited_in_vain(move: Move, failed_sources: set[Path]) -> str | None:
    """Why *move* may not be tried: a move it needs failed; else ``None``."""
    for needed in move.needs:
        if needed in failed_sources:
            return f"kept with {needed.name}, which could not be moved"
    return None


def _make(move: Move, run_id: str, cleaned: set[Path], run_log: RunLogger) -> _Outcome:
    """Make one move against the disk as it is now."""
    source, target = move.source, move.target
    taken = _taken(source, target)
    if taken and not move.replace:
        if target.is_file() and same_content(source, target):
            source.unlink()
            return _Outcome.ALREADY_THERE
        raise _TargetTaken(target)
    folders.create(target.parent, exist_ok=True)
    if target.parent not in cleaned:
        cleaned.add(target.parent)
        _remove_leftovers(target.parent, run_log)
    _move_file(
        source, target, replace=move.replace, replacing=move.replacing, run_id=run_id
    )
    return _Outcome.REPLACED if taken else _Outcome.MOVED


def _move_file(
    source: Path,
    target: Path,
    *,
    replace: bool,
    replacing: SizeAndDate | None,
    run_id: str,
) -> None:
    """Move one file to *target*, through a checked copy across drives.

    Without *replace* a file at *target* is never overwritten. With it, the
    old target stays whole until the new file takes its place.

    Raises:
        FileExistsError: *target* holds a file and *replace* is false.
        OSError: The move failed; the source is where it was.
    """
    try:
        try:
            _rename(source, target, replace=replace, replacing=replacing)
        except FileExistsError:
            raise
        except OSError as error:
            if not _is_cross_device(error):
                raise
            _copy_across(
                source, target, replace=replace, replacing=replacing, run_id=run_id
            )
    except PermissionError as error:
        denied = getattr(error, "winerror", None) == _WINERROR_ACCESS_DENIED
        if not (replace and denied and target.is_file()):
            raise
        raise _NotReplaced(
            "the file there could not be replaced: it may be open in another program"
        ) from None


def _refuse_other_file(target: Path, replacing: SizeAndDate | None) -> None:
    """Refuse to replace what is at *target* unless it is the file agreed to.

    A free target is fine: nothing is lost by moving there.

    Raises:
        _NotReplaced: A folder, a changed file or a read-only one is there.
    """
    try:
        found = size_and_date(target)
        mode = target.stat().st_mode
    except FileNotFoundError:
        return
    if stat.S_ISDIR(mode):
        raise _NotReplaced("a folder is there")
    if replacing is not None and found != replacing:
        raise _NotReplaced("the file there changed since the preview")
    if not mode & stat.S_IWRITE:
        raise _NotReplaced("the file there is read-only")


def _taken(source: Path, target: Path) -> bool:
    """True if *target* holds a file other than *source* itself."""
    if not _exists(target):
        return False
    try:
        return not target.samefile(source)
    except OSError:
        return True


def _exists(path: Path) -> bool:
    return path.exists() or path.is_symlink()


def _is_cross_device(error: OSError) -> bool:
    return (
        error.errno == errno.EXDEV
        or getattr(error, "winerror", None) == _WINERROR_NOT_SAME_DEVICE
    )


def _rename(
    source: Path,
    target: Path,
    *,
    replace: bool,
    replacing: SizeAndDate | None = None,
) -> None:
    """Rename on one drive; never overwrite unless *replace*, and then only
    the file *replacing* describes.

    ``os.replace`` swaps the target in atomically. Without *replace* the
    target is checked first, because POSIX ``rename`` would overwrite it;
    on Windows ``rename`` refuses an existing target by itself.
    """
    if replace:
        _refuse_other_file(target, replacing)
        os.replace(source, target)
        return
    if _exists(target):
        raise _TargetTaken(target)
    try:
        os.rename(source, target)
    except FileExistsError:
        raise _TargetTaken(target) from None


def _copy_across(
    source: Path,
    target: Path,
    *,
    replace: bool,
    replacing: SizeAndDate | None,
    run_id: str,
) -> None:
    """Copy to a hidden file by *target*, check it, swap it in, remove *source*.

    Any failure before the swap removes the copy and keeps the source.
    """
    partial = partial_path(target, run_id)
    try:
        shutil.copyfile(source, partial)
        _copy_times(source, partial)
        source_size = source.stat().st_size
        copy_size = partial.stat().st_size
        if copy_size != source_size:
            raise CopyMismatchError(source_size, copy_size)
        _rename_into_place(partial, target, replace=replace, replacing=replacing)
    except BaseException:
        _discard(partial)
        raise
    source.unlink()


def _discard(partial: Path) -> None:
    """Remove an unfinished copy, also one that took a read-only source's mode."""
    try:
        partial.unlink(missing_ok=True)
    except PermissionError:
        os.chmod(partial, stat.S_IWRITE)
        partial.unlink()


def _copy_times(source: Path, copy: Path) -> None:
    """Copy timestamps and mode as best effort; some shares refuse them."""
    try:
        shutil.copystat(source, copy)
    except OSError as error:
        log.warning("copy_metadata_skipped", source=str(source), error=str(error))


def _rename_into_place(
    partial: Path, target: Path, *, replace: bool, replacing: SizeAndDate | None
) -> None:
    """Rename the finished copy, retrying while another program holds it.

    An antivirus scan or a NAS indexer can open a new file for a moment,
    which makes the rename fail with a permission error on Windows.
    """
    for attempt in range(1, _RENAME_ATTEMPTS + 1):
        try:
            _rename(partial, target, replace=replace, replacing=replacing)
            return
        except FileExistsError:
            raise
        except PermissionError:
            if attempt == _RENAME_ATTEMPTS:
                raise
            time.sleep(_RENAME_PAUSE_S)


def _remove_leftovers(folder: Path, run_log: RunLogger) -> None:
    """Remove the temporary files an interrupted run left in *folder*."""
    try:
        entries = [
            e for e in folder.iterdir() if _LEFTOVER.fullmatch(e.name) and e.is_file()
        ]
    except OSError:
        return
    for entry in entries:
        try:
            entry.unlink()
        except OSError as error:
            run_log.warning("leftover_kept", file=str(entry), reason=_reason(error))
        else:
            run_log.info("leftover_removed", file=str(entry))


def _remove_if_empty(folder: Path, kept: list[Path], run_log: RunLogger) -> None:
    """Remove *folder* if it is empty; add it to *kept* if it cannot be.

    A folder with anything in it is left alone silently. Any other error
    clears the read-only bit and tries once more.
    """
    try:
        _rmdir(folder)
    except OSError as error:
        if error.errno not in (errno.ENOTEMPTY, errno.ENOENT):
            kept.append(folder)
            run_log.warning("folder_kept", folder=str(folder), reason=_reason(error))
        return
    run_log.info("folder_removed", folder=str(folder))


def _rmdir(folder: Path) -> None:
    try:
        folder.rmdir()
    except OSError as error:
        if error.errno == errno.ENOTEMPTY:
            raise
        os.chmod(folder, stat.S_IWRITE)
        folder.rmdir()


def _reason(error: BaseException) -> str:
    if isinstance(error, _NotReplaced):
        return str(error)
    if isinstance(error, _TargetTaken):
        return "target already exists"
    if getattr(error, "winerror", None) in _OPEN_ELSEWHERE:
        return "another program is using the file"
    # Only the system's words: the paths, which str() adds, are known already.
    words = error.strerror if isinstance(error, OSError) else None
    return words or str(error) or type(error).__name__


_WINERROR_ACCESS_DENIED = 5
_OPEN_ELSEWHERE = (32, 33)
"""Windows: the file, or a part of it, is locked by another program."""
