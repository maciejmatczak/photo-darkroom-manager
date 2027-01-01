"""The app's window with its transfer held back, to close it during a run.

A start script of the window tests, not part of the app: the first FILES
files move, and the next waits until RELEASE_FILE exists.

    python -m tests.end_to_end.held_app FILES RELEASE_FILE
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

from photo_darkroom_manager.core.adapters import builtin_transfer
from photo_darkroom_manager.gui import window


def main() -> None:
    allowed, release = int(sys.argv[1]), Path(sys.argv[2])
    move = builtin_transfer._make
    moved = 0

    def held_back(*args):
        nonlocal moved
        while moved >= allowed and not release.exists():
            time.sleep(0.05)
        moved += 1
        return move(*args)

    setattr(builtin_transfer, "_make", held_back)  # noqa: B010
    window.main()


if __name__ == "__main__":
    main()
