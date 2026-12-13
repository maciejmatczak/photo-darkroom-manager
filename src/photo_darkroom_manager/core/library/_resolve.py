"""Turn darkroom paths and typed ids into ids with the on-disk folder names.

The rules are ``domain.darkroom.Darkroom.id_of`` and the same-name rule of
``filesystem.names``; this module speaks the engine's string ids.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from photo_darkroom_manager.core.domain.darkroom import Darkroom, OutsideDarkroom
from photo_darkroom_manager.core.filesystem.names import find_same_name
from photo_darkroom_manager.core.library.tree import NodeId

PathOutsideDarkroomError = OutsideDarkroom
"""A path given as a darkroom node is not inside the darkroom."""


def on_disk_name(names: Iterable[str], part: str) -> str:
    """*part* as spelled in *names*: exact, else the one same-name match.

    Keeps *part* as typed when no single folder matches, so ids of folders
    that do not exist yet stay as the client wrote them. The same-name
    rule is ``filesystem.names``.
    """
    return find_same_name(names, part) or part


def _node_id(darkroom: Darkroom, path: Path) -> NodeId:
    parts = darkroom.id_of(path).parts
    return "/".join(parts)


def canonical_id(root: Path, node_id: NodeId) -> NodeId:
    """*node_id* with each part spelled as the folder on disk under *root*.

    Symlinks are not followed; parts with no folder on disk stay as typed.
    """
    if not node_id:
        return ""
    return _node_id(Darkroom(root), root.joinpath(*node_id.split("/")))


def resolve_path(root: Path, path: Path) -> NodeId:
    """Id of the darkroom folder at *path*; ``PathOutsideDarkroomError`` if outside.

    The path is made absolute and normalised (``.`` and ``..`` collapsed)
    without following symlinks, and compared with *root* ignoring case where
    the platform does.
    """
    return _node_id(Darkroom(root), path)
