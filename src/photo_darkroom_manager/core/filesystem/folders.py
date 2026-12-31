"""Creating and renaming folders, hiding what each OS does differently.

Promises: ``create`` and ``rename`` create missing parent folders; neither
replaces or merges into a folder or file already at the new path (a
``FileExistsError`` instead); a rename that changes only the letter case
of a name works on every system, through a temporary name; a folder
rename is one atomic step on one drive and never copies data. Any other
failure is the OS's ``OSError``, with the folder left where it was.
"""

from __future__ import annotations

import errno
import os
import uuid
from pathlib import Path

from photo_darkroom_manager.core.filesystem.names import same_name

__all__ = ["create", "rename"]


def create(folder: Path, *, exist_ok: bool = False) -> None:
    """Create *folder* and any missing parents.

    Raises:
        FileExistsError: Something is already at *folder* (unless
            *exist_ok* and it is a folder), or a file stands where a
            parent folder must go.
    """
    folder.mkdir(parents=True, exist_ok=exist_ok)


def rename(old: Path, new: Path) -> None:
    """Rename or move the folder *old* to *new* on the same drive.

    A rename to the same path does nothing. A new path that differs from
    the old only in letter case (or Unicode form), in the same parent, is
    a case-only rename: it goes through a temporary name, since some
    systems treat both spellings as one entry.

    Raises:
        FileNotFoundError: *old* does not exist.
        FileExistsError: Another folder or file is at *new*.
        OSError: The OS refused, e.g. *new* is on another drive.
    """
    if os.fspath(old) == os.fspath(new):  # Path equality ignores case on Windows
        return
    if old.parent == new.parent and same_name(old.name, new.name):
        _rename_case_only(old, new)
        return
    if _exists(new):
        raise FileExistsError(errno.EEXIST, "already exists", str(new))
    new.parent.mkdir(parents=True, exist_ok=True)
    # On POSIX os.rename would replace an empty folder at *new*; checked above.
    os.rename(old, new)


def _rename_case_only(old: Path, new: Path) -> None:
    """Rename through a temporary name in the same parent, then to *new*.

    If the second step fails, the folder is put back under *old*.
    """
    if not old.is_dir():
        raise FileNotFoundError(errno.ENOENT, "no such folder", str(old))
    if _exists(new) and not _same_entry(old, new):
        raise FileExistsError(errno.EEXIST, "already exists", str(new))
    temporary = old.with_name(f".{old.name}.renaming-{uuid.uuid4().hex[:8]}")
    os.rename(old, temporary)
    try:
        os.rename(temporary, new)
    except BaseException:
        os.rename(temporary, old)
        raise


def _exists(path: Path) -> bool:
    return path.exists() or path.is_symlink()


def _same_entry(a: Path, b: Path) -> bool:
    try:
        return a.samefile(b)
    except OSError:
        return False
