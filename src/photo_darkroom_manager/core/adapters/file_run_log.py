"""RunLog kept as files: one new text file per run, in one folder.

A run's file is named ``{YYYY-MM-DD}_{HHMMSS}_{action}_{path}.log``, so
sorting the names sorts the runs by when they started; the path is made
safe for a file name and shortened. Each line is ``key='value'`` pairs:
the event, its fields, the level and a local timestamp.

Promises: every run gets a file of its own, also two runs started in the
same second; each line is in the file as soon as it is written; the
logger is isolated, built with ``logging.Logger`` rather than
``getLogger``, so it inherits none of the app log's handlers and changes
no global logging config; the file is closed when the run's block ends,
also on an error.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path, PurePath

import structlog
from structlog.stdlib import BoundLogger, ProcessorFormatter

from photo_darkroom_manager.core.ports.run_log import RunLogger

__all__ = ["FileRunLog", "file_handler", "line_logger", "log_file_path"]

_SLUG_LENGTH = 60
_UNSAFE_IN_NAME = re.compile(r'[\s<>:"/\\|?*\x00-\x1f~]+')


class FileRunLog:
    """Writes each run's record to a new file in *folder*.

    Args:
        folder: Where the files go; created when the first run starts.
    """

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    @contextmanager
    def start(self, action: str, path: PurePath) -> Iterator[RunLogger]:
        """Open a new file for one run of *action* on *path*; close it after.

        Raises:
            OSError: The folder or the file cannot be created.
        """
        self.folder.mkdir(parents=True, exist_ok=True)
        started = datetime.now()
        while True:
            log_file = log_file_path(self.folder, started, action, str(path))
            try:
                handler = file_handler(log_file, exclusive=True)
            except FileExistsError:  # another run took the name meanwhile
                continue
            break
        base = logging.Logger(f"run.{action}", logging.INFO)
        base.addHandler(handler)
        try:
            yield RunLogger(line_logger(base), log_file)
        finally:
            base.removeHandler(handler)
            handler.close()


def log_file_path(folder: Path, started: datetime, action: str, subject: str) -> Path:
    """A free path ``{YYYY-MM-DD}_{HHMMSS}_{action}_{subject}.log`` in *folder*.

    *subject* is made safe for a file name: spaces, separators and other
    unsafe characters become ``-``, and it is cut to 60 characters. A name
    already taken gets ``_2``, ``_3``, ... so two runs never share a file.
    """
    parts = [f"{started:%Y-%m-%d}_{started:%H%M%S}", _slug(action), _slug(subject)]
    stem = "_".join(part for part in parts if part)
    path = folder / f"{stem}.log"
    suffix = 2
    while path.exists():
        path = folder / f"{stem}_{suffix}.log"
        suffix += 1
    return path


def file_handler(log_file: Path, *, exclusive: bool = False) -> logging.FileHandler:
    """A handler writing ``key='value'`` lines to *log_file*, opened now.

    Args:
        log_file: The file; created, or appended to.
        exclusive: Refuse a file that exists (``FileExistsError``).
    """
    handler = logging.FileHandler(log_file, mode="x" if exclusive else "a",
                                  encoding="utf-8")  # fmt: skip
    handler.setFormatter(
        ProcessorFormatter(processor=structlog.processors.KeyValueRenderer())
    )
    return handler


def line_logger(logger: logging.Logger) -> BoundLogger:
    """A structlog logger over *logger*, independent of global configuration.

    Each line gets its level and a local timestamp; ``exception`` adds the
    traceback.
    """
    return structlog.wrap_logger(
        logger,
        wrapper_class=BoundLogger,
        processors=[
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=False),
            structlog.processors.format_exc_info,
            ProcessorFormatter.wrap_for_formatter,
        ],
    )


def _slug(text: str) -> str:
    """*text* for a file name: unsafe characters and spaces become ``-``."""
    slug = _UNSAFE_IN_NAME.sub("-", text).strip("-.")
    return slug[:_SLUG_LENGTH].rstrip("-.")
