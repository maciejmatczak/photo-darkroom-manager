"""The file transfer: moving planned files into place, one by one.

The use case plans the moves and settles the clashes it knows of; the
transfer carries them out against the disk as it is now, and removes the
folders a move left empty when asked. It knows no choices: replacing is a
flag on each ``Move``.

Promises, kept by every adapter (the transfer contract suite in
``tests/core/ports/test_file_transfer.py`` checks them):

- A file never appears half-written at its target, and is never lost: a
  move either completes or leaves the source where it was.
- A target with the same content as its source means an earlier run was
  interrupted: the move is finished by removing the source.
- Any other file at the target, taken since the preview, is a failure,
  never an overwrite, unless ``Move.replace``.
- A replace is made only if the file at the target still has the size and
  date in ``Move.replacing``, looked at just before the swap, also after a
  long copy; otherwise it is a failure. The look and the swap are two
  steps: a change in the instant between them is not noticed, and neither
  is one that keeps both the size and the date.
- A read-only file is not replaced; that is a failure.
- A failed file never stops the others, except a move that ``needs`` it:
  that one is not tried, and is a failure saying which file it waited for.
- The watch is asked ``cancelled()`` only between files; once it says
  stop, the rest are not reached and stay where they were.
- The watch is told of each file before work on it begins, and once more
  at the end, whether the run finished or was stopped.
- Each file's outcome is written to the run logger; temporary files are
  hidden from other programs and cleaned by the transfer itself.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from photo_darkroom_manager.core.domain.move import Move
from photo_darkroom_manager.core.ports.run_log import RunLogger

__all__ = ["FileTransfer", "RunWatch", "TransferFailure", "TransferResult"]


@dataclass(frozen=True)
class TransferFailure:
    """A move the transfer could not make; its source stays where it was.

    Args:
        move: The move, with full paths; a report turns the source into a
            path in the darkroom.
        reason: Why, in one line.
    """

    move: Move
    reason: str


@dataclass(frozen=True)
class TransferResult:
    """What a transfer did with each move it was given.

    Every move is in exactly one list.

    Args:
        moved: Moves to a free target, and moves finished because the
            target already held the same content.
        replaced: Moves that replaced a file at their target
            (``Move.replace``).
        failed: Moves that could not be made, with why.
        not_reached: Moves left untouched because the watch said stop.
        cancelled: True when the watch said stop before the last move.
    """

    moved: list[Move] = field(default_factory=list)
    replaced: list[Move] = field(default_factory=list)
    failed: list[TransferFailure] = field(default_factory=list)
    not_reached: list[Move] = field(default_factory=list)
    cancelled: bool = False


class RunWatch(Protocol):
    """How a client follows a run and stops it; given by the client."""

    def progress(self, done: int, total: int, current: Path | None) -> None:
        """*done* of *total* files are finished; *current* is next.

        Called before each move is begun, and once after the last one, so
        that a client can name the file a long copy is working on.

        Args:
            done: How many moves are finished, failed ones included.
            total: How many moves the run was given.
            current: The source of the move about to be made; ``None`` when
                no more will be: all are finished, or the run was stopped.
        """
        ...

    def cancelled(self) -> bool:
        """True once the user asked to stop; asked between files."""
        ...


class FileTransfer(Protocol):
    """Moves files into place and cleans up after a move."""

    def run(
        self, moves: Sequence[Move], watch: RunWatch, run_log: RunLogger
    ) -> TransferResult:
        """Make *moves* in order, telling *watch* how far it got.

        Missing target folders are created. A failure is reported in the
        result, never raised.
        """
        ...

    def remove_empty_folders(self, under: Path, run_log: RunLogger) -> list[Path]:
        """Remove the empty folders under *under*, and *under* if it is empty.

        A folder with anything in it stays. A folder that is empty but
        cannot be removed (held open by another program) stays too and is
        returned; that is not an error.

        Returns:
            The empty folders kept.
        """
        ...
