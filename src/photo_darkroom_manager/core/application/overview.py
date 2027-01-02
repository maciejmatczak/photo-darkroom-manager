"""Overview: reading what the darkroom holds, as a tree.

A query: it reads the disk each time and holds nothing between calls. The
tree is an immutable ``FolderView``; what is known of it between readings is
``known_darkroom``'s.

Promises: nothing is changed, and no run lock is taken. A folder that is
not part of the layout is shown by name and kind only: it is never
walked into, and has no counts. A project folder is one entry with the counts
of all it holds: the folders in it are the other program's business. Photos,
videos, sidecars, other files and all files are counted directly in a folder
and, in ``total``, below it; so are the untidy photos and videos of a device
folder and those in it.
A folder that cannot be listed is unknown, with the reason, never empty; a
project folder is unknown when anything in it cannot be. A file that cannot be
looked at is counted by its name. A folder that is gone, also between listing
and reading, is left out. A darkroom that is away or cannot be read is a
refusal that names its folder. ``actions`` answers from what the view says and
the settings only, never from the disk, so it is cheap to ask when drawing
menus; whether the showroom or archive is reachable is checked when a use case
that needs it is asked, not here.
"""

from __future__ import annotations

import errno
import os
import stat
from pathlib import Path

from photo_darkroom_manager.core.domain.darkroom import (
    Darkroom,
    DarkroomAway,
    NoSuchFolder,
)
from photo_darkroom_manager.core.domain.darkroom_path import DarkroomPath
from photo_darkroom_manager.core.domain.device_view import withheld_actions
from photo_darkroom_manager.core.domain.folder_view import (
    Action,
    Counts,
    FolderKind,
    FolderView,
)
from photo_darkroom_manager.core.domain.media import FolderMedia, group_files
from photo_darkroom_manager.core.domain.tidy_recipe import TidyRecipe
from photo_darkroom_manager.core.domain.unreadable import (
    Unreadable,
    why_unreadable,
)

__all__ = ["Overview"]


class Overview:
    """Shows one darkroom.

    Args:
        darkroom: The darkroom: where each folder is on disk.
        recipe: Counts each folder's untidy photos and videos.
        culling: True when a command for culling is set.
        editing: True when a command for editing is set.
    """

    def __init__(
        self,
        darkroom: Darkroom,
        recipe: TidyRecipe,
        *,
        culling: bool = False,
        editing: bool = False,
    ) -> None:
        self._darkroom = darkroom
        self.recipe = recipe
        self.culling = culling
        self.editing = editing

    def folder(self, path: DarkroomPath) -> FolderView:
        """The folder at *path* and everything below it, spelled as on disk.

        Raises:
            NoSuchFolder: There is no folder at *path*; ``DarkroomAway`` when
                the darkroom is not there.
            Unreadable: The darkroom cannot be read.
        """
        self._require_darkroom()
        path = self._darkroom.spelled_as_on_disk(path)
        kind = self._darkroom.kind_of(path)
        try:
            found = os.stat(self._darkroom.on_disk(path))
        except (FileNotFoundError, NotADirectoryError):
            raise NoSuchFolder(path) from None
        except OSError as error:  # a folder above it cannot be entered
            return FolderView.of(path, kind, None, problem=why_unreadable(error))
        view = self._view(path, kind) if stat.S_ISDIR(found.st_mode) else None
        # A drive that went while it was read would have looked like an empty one.
        self._require_darkroom()
        if view is None:
            raise NoSuchFolder(path)
        return view

    def actions(self, folder: FolderView) -> frozenset[Action]:
        """What the user can do to *folder*: what its kind allows, less
        culling and editing when no command is set, and less what a device's
        view withholds."""
        allowed = set(folder.kind.actions - withheld_actions(folder))
        if not self.culling:
            allowed.discard(Action.CULL)
        if not self.editing:
            allowed.discard(Action.EDIT)
        return frozenset(allowed)

    def _require_darkroom(self) -> None:
        root = self._darkroom.root
        try:
            with os.scandir(root) as entries:
                next(entries, None)
        except (FileNotFoundError, NotADirectoryError):
            raise DarkroomAway(root) from None
        except OSError as error:
            raise Unreadable(f"the darkroom folder {root}", error) from error

    def _view(self, path: DarkroomPath, kind: FolderKind) -> FolderView | None:
        """The folder at *path*; ``None`` when it is gone."""
        if kind is FolderKind.UNRECOGNISED:
            return FolderView.of(path, kind, None)
        folder = self._darkroom.on_disk(path)
        try:
            if kind is FolderKind.PROJECT:
                return FolderView.of(path, kind, _count_all(folder))
            subfolders, files = _listing(folder)
        except (FileNotFoundError, NotADirectoryError):
            return None
        except OSError as error:
            return FolderView.of(path, kind, None, problem=why_unreadable(error))
        media = group_files(files)
        views = (
            self._view(
                DarkroomPath(path / name), self._darkroom.kind_of_child(kind, name)
            )
            for name, _ in subfolders
        )
        return FolderView.of(
            path,
            kind,
            _count(media),
            untidy_here=self.recipe.untidy_media_in(path, media),
            children=tuple(view for view in views if view is not None),
        )


def _listing(folder: Path) -> tuple[list[tuple[str, bool]], list[Path]]:
    """The folders directly in *folder*, by name and each with whether it is a
    link, and the files.

    Raises:
        OSError: *folder* cannot be listed.
    """
    folders: list[tuple[str, bool]] = []
    files: list[Path] = []
    with os.scandir(folder) as entries:
        for entry in entries:
            try:
                if entry.is_dir():
                    folders.append((entry.name, entry.is_symlink()))
                elif entry.is_file():
                    files.append(folder / entry.name)
            except OSError as error:
                if error.errno != errno.ELOOP:  # a link to itself is nothing
                    files.append(folder / entry.name)
    return sorted(folders), files


def _count_all(folder: Path) -> Counts:
    """What is in *folder* and everywhere below it, links to folders left out.

    Raises:
        OSError: *folder*, or a folder below it, cannot be listed.
    """
    subfolders, files = _listing(folder)
    total = _count(group_files(files))
    for name, linked in subfolders:
        if not linked:
            try:
                total += _count_all(folder / name)
            except (FileNotFoundError, NotADirectoryError):
                continue  # gone since it was listed
    return total


def _count(media: FolderMedia) -> Counts:
    things = media.photos + media.videos
    sidecars = sum(len(t.sidecars) for t in things)
    return Counts(
        photos=len(media.photos),
        videos=len(media.videos),
        sidecars=sidecars,
        other=len(media.others),
        files=sum(len(t.files) for t in things) + len(media.others),
    )
