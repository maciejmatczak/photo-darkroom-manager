"""Overview: what the darkroom holds, as a tree the client keeps.

A query: it reads the disk each time and holds nothing between calls, so
nothing in the core goes stale. The tree is an immutable ``FolderView``;
the client refreshes the parts a report says changed, and the view works
the sums out again (``FolderView.replaced``).

Promises: nothing is changed, and no run lock is taken. A folder that is
not part of the layout is shown by name and kind only: it is never
walked into, and has no counts. Files are counted by what they are
(photo, video, other), directly in a folder and, in ``total``, below it;
so are the untidy files of a batch and the folders in it.
A folder that cannot be read counts as empty. ``actions`` answers from
the kind and the settings only, never from the disk, so it is cheap to
ask when drawing menus; whether the showroom or archive is reachable is
checked when a use case that needs it is asked, not here.
"""

from __future__ import annotations

from pathlib import Path

from photo_darkroom_manager.core.domain.darkroom import (
    Darkroom,
    folder_kind,
    kind_of_child,
)
from photo_darkroom_manager.core.domain.darkroom_path import DARKROOM, DarkroomPath
from photo_darkroom_manager.core.domain.folder_view import (
    Action,
    Counts,
    FolderKind,
    FolderView,
)
from photo_darkroom_manager.core.domain.media import MediaKind, kind_of
from photo_darkroom_manager.core.domain.tidy_recipe import TidyRecipe

__all__ = ["Overview"]


class Overview:
    """Shows one darkroom.

    Args:
        darkroom: The darkroom: where each folder is on disk.
        recipe: Counts each folder's untidy files.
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

    def darkroom(self) -> FolderView:
        """The whole tree.

        Raises:
            NoSuchFolder: The darkroom folder is not there.
        """
        return self.folder(DARKROOM)

    def folder(self, path: DarkroomPath) -> FolderView:
        """The folder at *path* and everything below it, spelled as on disk.

        Raises:
            NoSuchFolder: There is no folder at *path*.
        """
        path = self._darkroom.spelled_as_on_disk(path)
        self._darkroom.require_folder(path)
        return self._view(path, folder_kind(path))

    def actions(self, folder: FolderView) -> frozenset[Action]:
        """What the user can do to *folder*: what its kind allows, less
        culling and editing when no command is set."""
        allowed = set(folder.kind.actions)
        if not self.culling:
            allowed.discard(Action.CULL)
        if not self.editing:
            allowed.discard(Action.EDIT)
        return frozenset(allowed)

    def _view(self, path: DarkroomPath, kind: FolderKind) -> FolderView:
        if kind is FolderKind.UNRECOGNISED:
            return FolderView.of(path, kind, None)
        folder = self._darkroom.on_disk(path)
        children = tuple(
            self._view(DarkroomPath(path / name), kind_of_child(kind, name))
            for name in _subfolder_names(folder)
        )
        return FolderView.of(
            path,
            kind,
            _count(folder),
            untidy_here=self._untidy_here(path, kind),
            children=children,
        )

    def _untidy_here(self, path: DarkroomPath, kind: FolderKind) -> int:
        in_a_batch = kind in (FolderKind.BATCH, FolderKind.BUCKET, FolderKind.SUBFOLDER)
        return self.recipe.untidy_files_in(path) if in_a_batch else 0


def _subfolder_names(folder: Path) -> list[str]:
    try:
        return sorted(p.name for p in folder.iterdir() if p.is_dir())
    except OSError:
        return []


def _count(folder: Path) -> Counts:
    photos = videos = other = 0
    try:
        for item in folder.iterdir():
            if not item.is_file():
                continue
            kind = kind_of(item)
            if kind is MediaKind.PHOTO:
                photos += 1
            elif kind is MediaKind.VIDEO:
                videos += 1
            else:
                other += 1
    except OSError:
        pass
    return Counts(photos, videos, other)
