"""Turn a TARGET argument into a darkroom path: ``id:`` ids, paths, bare names.

This is input syntax only: which folder a path or id names is the core's
answer when a use case is asked. The darkroom's folder (a setting) is the
only fact needed to read a path typed on the command line.
"""

from __future__ import annotations

import os
from pathlib import Path, PurePosixPath

from photo_darkroom_manager.core import DARKROOM, DarkroomPath, darkroom_path

ID_PREFIX = "id:"


class AmbiguousTargetError(ValueError):
    """A bare target names one folder as an id and another as a path."""

    def __init__(self, text: str, as_id: DarkroomPath, as_path: DarkroomPath) -> None:
        super().__init__(
            f"{text!r} names two folders: id {as_id.as_posix()!r} "
            f"and path {as_path.as_posix()!r}"
        )
        self.text = text
        self.as_id = as_id
        self.as_path = as_path


class OutsideDarkroomError(ValueError):
    """A path or id given as a folder of the darkroom is not inside it."""

    def __init__(self, path: Path | str, root: Path) -> None:
        super().__init__(f"{path} is outside the darkroom {root}")
        self.path = path
        self.root = root


def resolve(text: str, cwd: Path, darkroom: Path) -> DarkroomPath:
    """The darkroom path for *text*, read as an ``id:`` id, a path, or a
    bare target.

    An absolute path, or one starting with ``.``, is a path relative to
    *cwd*. Bare text counts as a path when that folder exists inside the
    darkroom, and as an id when its folder exists; one that names neither
    is kept as an id so the core can answer.

    Raises:
        OutsideDarkroomError: The path is not inside the darkroom, or the
            id climbs out of it.
        AmbiguousTargetError: Bare text names two different folders.
    """
    if text.startswith(ID_PREFIX):
        return _as_id(text[len(ID_PREFIX) :], darkroom)
    if text == "":
        return DARKROOM
    path = Path(text)
    if path.is_absolute() or text.startswith("."):
        return _inside(cwd / path, darkroom)
    return _bare(text, cwd / path, darkroom)


def default_target(cwd: Path, darkroom: Path) -> DarkroomPath:
    """The folder at *cwd* when it is in the darkroom, else the darkroom."""
    try:
        return _inside(cwd, darkroom)
    except OutsideDarkroomError:
        return DARKROOM


def device_name(text: str, cwd: Path, darkroom: Path) -> str:
    """The device a ``new-batch`` target names: a device folder (as a path
    or an id) or a plain name, which may not exist yet.

    Raises:
        OutsideDarkroomError: The target is a path outside the darkroom, or
            a path deeper than a device folder.
    """
    if text.startswith(ID_PREFIX):
        return _one_part(_as_id(text[len(ID_PREFIX) :], darkroom), text, darkroom)
    path = Path(text)
    if path.is_absolute() or text.startswith("."):
        return _one_part(_inside(cwd / path, darkroom), text, darkroom)
    return text


def _one_part(path: DarkroomPath, text: str, darkroom: Path) -> str:
    if len(path.parts) != 1:
        raise OutsideDarkroomError(text, darkroom)
    return path.parts[0]


def _as_id(text: str, darkroom: Path) -> DarkroomPath:
    try:
        return darkroom_path(text.replace("\\", "/").strip("/"))
    except ValueError:
        raise OutsideDarkroomError(text, darkroom) from None


def _inside(path: Path, darkroom: Path) -> DarkroomPath:
    root = Path(os.path.normpath(os.path.abspath(darkroom))).parts
    parts = Path(os.path.normpath(os.path.abspath(path))).parts
    head = parts[: len(root)]
    if len(head) < len(root) or [os.path.normcase(p) for p in head] != [
        os.path.normcase(p) for p in root
    ]:
        raise OutsideDarkroomError(path, darkroom)
    return DarkroomPath(PurePosixPath(*parts[len(root) :]))


def _bare(text: str, candidate: Path, darkroom: Path) -> DarkroomPath:
    as_path: DarkroomPath | None = None
    if candidate.is_dir():
        try:
            as_path = _inside(candidate, darkroom)
        except OutsideDarkroomError:
            as_path = None

    try:
        as_id = _as_id(text, darkroom)
    except OutsideDarkroomError:
        if as_path is None:
            raise
        return as_path
    as_id_counts = darkroom.joinpath(*as_id.parts).is_dir()

    if as_path is not None and as_id_counts and as_path != as_id:
        raise AmbiguousTargetError(text, as_id, as_path)
    return as_path if as_path is not None else as_id
