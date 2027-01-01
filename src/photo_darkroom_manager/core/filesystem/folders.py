"""Creating, renaming and finding folders, hiding what each OS does
differently.

Promises: ``create`` and ``rename`` create missing parent folders; neither
replaces or merges into a folder or file already at the new path (a
``FileExistsError`` instead); a rename that changes only the letter case
of a name works on every system, through a temporary name; a folder
rename is one atomic step on one drive and never copies data. Any other
failure is the OS's ``OSError``, with the folder left where it was and the
parent folder made for it removed again.
A ``FolderFinder`` changes nothing: it finds a folder by the same-name rule
and lists each folder on the way only once, however often it is asked.
"""

from __future__ import annotations

import contextlib
import errno
import os
import uuid
from dataclasses import dataclass
from pathlib import Path

from photo_darkroom_manager.core.filesystem.names import find_same_name, same_name

__all__ = ["FolderFinder", "FoundFolder", "create", "rename"]


@dataclass(frozen=True)
class FoundFolder:
    """What a search for a folder came to.

    Args:
        folder: The folder, spelled as on disk; ``None`` when there is none.
        file_in_the_way: A file that stands where the folder, or one on the
            way to it, would be.
    """

    folder: Path | None
    file_in_the_way: Path | None = None


class FolderFinder:
    """Finds folders below *root*, remembering what it has listed.

    One finder answers from one reading of the disk: make a new one to see
    changes. It lists folders instead of asking about each path, so many
    searches below the same folders stay quick, on a network drive too.
    """

    def __init__(self, root: Path) -> None:
        self.root = root
        self._listings: dict[Path, tuple[list[str], list[str]] | OSError] = {}

    def find(self, wanted: Path) -> FoundFolder:
        """The folder that is *wanted*, a path below the root.

        Raises:
            OSError: A folder on the way, the root included, cannot be listed.
        """
        folder = self.root
        for part in wanted.relative_to(self.root).parts:
            folders, files = self._listing(folder)
            name = find_same_name(folders, part)
            if name is None:
                file = find_same_name(files, part)
                return FoundFolder(None, folder / file if file else None)
            folder = folder / name
        return FoundFolder(folder)

    def _listing(self, folder: Path) -> tuple[list[str], list[str]]:
        """The names of the folders and of the files directly in *folder*."""
        if folder not in self._listings:
            try:
                folders: list[str] = []
                files: list[str] = []
                with os.scandir(folder) as entries:
                    for entry in entries:
                        (folders if entry.is_dir() else files).append(entry.name)
                self._listings[folder] = (folders, files)
            except OSError as error:
                self._listings[folder] = error
        listing = self._listings[folder]
        if isinstance(listing, OSError):
            raise listing
        return listing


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
    made_parent = not new.parent.exists()
    new.parent.mkdir(parents=True, exist_ok=True)
    try:
        # On POSIX os.rename would replace an empty folder at *new*; checked above.
        os.rename(old, new)
    except OSError:
        if made_parent:
            with contextlib.suppress(OSError):  # something else is in it now
                new.parent.rmdir()
        raise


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
