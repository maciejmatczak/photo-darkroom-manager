"""SettingsStore as a YAML file: ``config.yaml`` in the user's config folder.

The file maps each setting's name to its value, as the user may also
write it by hand::

    darkroom: D:/Photos/darkroom
    showroom: //nas/photos
    archive: //nas/archive
    devices: Camera, Phone
    cull_command: '"C:/Program Files/Viewer/viewer.exe" "{folder}"'

Settings are read and written field by field from ``Settings`` itself, so
a new setting of a known kind (a path, text, a number, a yes/no, a choice,
or a value object around one of those) needs no change here. A folder is
read as a full path: ``~`` expanded, a relative path taken from the
current folder. Links are not followed and nothing is looked at, so a
network folder that is off does not hold up reading the file.

``load`` is asked again and again, so it parses the file only when its
content is not what it parsed last. The content is compared whole, not its
date or size: two writes within the clock's resolution are told apart.

Promises: ``save`` keeps the keys of the file it does not own (such as a
client's ``log_level``) and leaves out settings at their default, so the
file stays the one written before this store existed; ``load`` ignores
keys it does not know, gives a missing optional setting its default, and
refuses the rest with ``SettingsUnreadable``, naming each key at fault.

``save`` writes a temporary file beside the settings and swaps it in, so a
crash leaves the old file or the new one. A file that is not a YAML mapping
is first copied to ``config.broken.yaml`` (then ``-2``, ``-3``), never over
an earlier copy. A read-only file is refused, not replaced.
"""

from __future__ import annotations

import contextlib
import dataclasses
import errno
import os
import stat
import tempfile
import time
import types
from collections.abc import Callable
from enum import Enum
from pathlib import Path
from typing import Any, Union, get_args, get_origin, get_type_hints

import structlog
import yaml

from photo_darkroom_manager.core.domain.settings import Settings, SettingTexts
from photo_darkroom_manager.core.ports.settings_store import (
    FILE,
    SettingsUnreadable,
    StoredTexts,
)

__all__ = ["FILE_NAME", "YamlSettingsStore", "read_mapping", "write_mapping"]

log = structlog.get_logger(__name__)

FILE_NAME = "config.yaml"
"""The settings file's name in its folder."""

_SCALARS: tuple[type, ...] = (str, bool, int, float)

_TRIES = 20
_PAUSE_S = 0.05
"""Windows refuses to swap a file that another program is reading, for as
long as it reads it; this long is waited."""


class YamlSettingsStore:
    """Keeps the settings in ``config.yaml`` in *folder*.

    Args:
        folder: The user's config folder; created on the first save.
    """

    def __init__(self, folder: Path) -> None:
        self.file = folder / FILE_NAME
        self._parsed: tuple[bytes, Settings] | None = None
        """The content read last that holds settings, and those."""

    @property
    def location(self) -> Path:
        return self.file

    def read_texts(self) -> StoredTexts | None:
        """Each setting as the file holds it; ``None`` when there is no file."""
        try:
            data = read_mapping(self.file)
        except SettingsUnreadable as unreadable:
            return StoredTexts(problems=dict(unreadable.problems))
        if data is None:
            return None
        texts: dict[str, str] = {}
        for field, _kind in _fields():
            value = data.get(field.name)
            if value is not None:
                texts[field.name] = _as_text(value)
        try:
            self._settings_from(data)
        except SettingsUnreadable as unreadable:
            return StoredTexts(SettingTexts(**texts), dict(unreadable.problems))
        return StoredTexts(SettingTexts(**texts))

    def load(self) -> Settings | None:
        """The settings in the file; ``None`` when there is no file.

        Raises:
            SettingsUnreadable: The file cannot be read, is not a mapping,
                lacks a required setting or holds a value of the wrong kind.
        """
        content = _read(self.file)
        if content is None:
            return None
        parsed = self._parsed
        if parsed is not None and parsed[0] == content:
            return parsed[1]
        settings = self._settings_from(_mapping(self.file, content))
        self._parsed = (content, settings)
        return settings

    def _settings_from(self, data: dict[str, object]) -> Settings:
        values: dict[str, Any] = {}
        problems: dict[str, str] = {}
        for field, kind in _fields():
            if field.name not in data or data[field.name] is None:
                if _required(field):
                    problems[field.name] = "missing"
                continue
            try:
                values[field.name] = _from_yaml(kind, data[field.name])
            except ValueError as error:
                problems[field.name] = str(error)
        if problems:
            raise SettingsUnreadable(problems)
        return Settings(**values)

    def save(self, settings: Settings) -> Path | None:
        """Write *settings* to the file, keeping the keys it does not own.

        Returns:
            Where the old file was copied, when it was not a YAML mapping.

        Raises:
            OSError: The folder or the file cannot be written.
        """
        kept = None
        try:
            data = read_mapping(self.file) or {}
        except SettingsUnreadable:
            data = {}  # a broken file is replaced, not merged
            kept = _copy_aside(self.file)
        for field, _kind in _fields():
            value = getattr(settings, field.name)
            if not _required(field) and value == field.default:
                data.pop(field.name, None)
            else:
                data[field.name] = _to_yaml(value)
        write_mapping(self.file, data)
        log.info("settings_saved", file=str(self.file))
        return kept


def read_mapping(file: Path) -> dict[str, object] | None:
    """The keys and values in the YAML *file*; ``None`` when it does not exist.

    An empty file is an empty mapping.

    Raises:
        SettingsUnreadable: The file cannot be read, is not YAML, or holds
            something other than a mapping; the problem is under ``FILE``.
    """
    content = _read(file)
    return None if content is None else _mapping(file, content)


def _read(file: Path) -> bytes | None:
    """What *file* holds; ``None`` when it does not exist."""
    if not file.exists():
        return None
    try:
        return _waiting_for_other_programs(file.read_bytes)
    except OSError as error:
        raise _unreadable(file, error) from None


def _mapping(file: Path, content: bytes) -> dict[str, object]:
    """The keys and values in *content*, which was read from *file*."""
    try:
        data = yaml.safe_load(content.decode("utf-8"))
    except (UnicodeDecodeError, yaml.YAMLError, ValueError) as error:
        raise _unreadable(file, error) from None
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise SettingsUnreadable({FILE: "file must contain a mapping of keys"})
    return {str(key): value for key, value in data.items()}


def _unreadable(file: Path, error: Exception) -> SettingsUnreadable:
    return SettingsUnreadable({FILE: f"cannot read {file}: {_why_not_yaml(error)}"})


def _why_not_yaml(error: Exception) -> str:
    """Where and why, without the parser's own report of its input."""
    if isinstance(error, yaml.MarkedYAMLError) and error.problem_mark:
        mark = error.problem_mark
        return f"line {mark.line + 1}, column {mark.column + 1}: {error.problem}"
    return str(error)


def write_mapping(file: Path, data: dict[str, object]) -> None:
    """Write *data* to the YAML *file*, creating its folder.

    The file is replaced in one step: it is the old one or the new one,
    whole. A link keeps pointing where it did.

    Raises:
        OSError: The folder or the file cannot be written.
    """
    target = file.resolve() if file.is_symlink() else file
    target.parent.mkdir(parents=True, exist_ok=True)
    mode = _mode_of(target)
    if mode is not None and not mode & stat.S_IWRITE:
        # A swap would replace it: on Linux even a read-only file.
        raise PermissionError(errno.EACCES, "the file is read-only", str(target))
    _remove_leftovers(target)
    handle, name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
    )
    temporary = Path(name)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            yaml.safe_dump(data, stream, default_flow_style=False, allow_unicode=True)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, mode if mode is not None else 0o644)
        _waiting_for_other_programs(lambda: os.replace(temporary, target))
    finally:
        with contextlib.suppress(OSError):
            temporary.unlink()


def _mode_of(file: Path) -> int | None:
    try:
        return stat.S_IMODE(file.stat().st_mode)
    except FileNotFoundError:
        return None


def _remove_leftovers(file: Path) -> None:
    """Remove the temporary files of writes that were cut off."""
    for leftover in file.parent.glob(f".{file.name}.*.tmp"):
        with contextlib.suppress(OSError):
            leftover.unlink()


def _copy_aside(file: Path) -> Path:
    """Copy *file* next to itself, never over another file; return the copy."""
    content = file.read_bytes()
    number = 1
    while True:
        suffix = "" if number == 1 else f"-{number}"
        copy = file.with_name(f"{file.stem}.broken{suffix}{file.suffix}")
        try:
            with open(copy, "xb") as stream:
                stream.write(content)
            return copy
        except FileExistsError:
            # The same content is kept already, by a save that then failed.
            if copy.is_file() and copy.read_bytes() == content:
                return copy
            number += 1


def _waiting_for_other_programs[T](act: Callable[[], T]) -> T:
    for _ in range(_TRIES - 1):
        try:
            return act()
        except PermissionError:
            time.sleep(_PAUSE_S)
    return act()


def _as_text(value: object) -> str:
    """A value of the file as text: text as it is, anything else as YAML."""
    if isinstance(value, str):
        return value
    written = yaml.safe_dump(
        value, default_flow_style=True, allow_unicode=True, width=10**9
    )
    return written.removesuffix("\n").removesuffix("\n...")


def _fields() -> list[tuple[dataclasses.Field[Any], type]]:
    """Each setting, with its kind: the type, without ``None``."""
    hints = get_type_hints(Settings)
    return [(f, _without_none(hints[f.name])) for f in dataclasses.fields(Settings)]


def _without_none(hint: Any) -> type:
    if get_origin(hint) in (Union, types.UnionType):
        (kind,) = [arg for arg in get_args(hint) if arg is not type(None)]
        return kind
    return hint


def _required(field: dataclasses.Field[Any]) -> bool:
    return (
        field.default is dataclasses.MISSING
        and field.default_factory is dataclasses.MISSING
    )


def _from_yaml(kind: type, value: object) -> object:
    """*value* from the file as a value of *kind*.

    Raises:
        ValueError: *value* is not of that kind; the message says why.
    """
    if issubclass(kind, Enum):
        choices = [member.value for member in kind]
        if value not in choices:
            raise ValueError(f"must be one of: {', '.join(map(str, choices))}")
        return kind(value)
    if kind is Path:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("must be a folder path")
        return Path(value).expanduser().absolute()
    if dataclasses.is_dataclass(kind):
        (inner,) = dataclasses.fields(kind)
        inner_kind = get_type_hints(kind)[inner.name]
        return kind(_from_yaml(inner_kind, value))
    if kind in _SCALARS:
        if type(value) is not kind and not (kind is float and type(value) is int):
            raise ValueError(f"must be {_KIND_NAMES.get(kind, kind.__name__)}")
        return value
    raise TypeError(f"no YAML form for settings of type {kind!r}")


def _to_yaml(value: object) -> object:
    """*value* as the file holds it: text, a number, a yes/no."""
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Path):
        return str(value)
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        (inner,) = dataclasses.fields(value)
        return _to_yaml(getattr(value, inner.name))
    return value


_KIND_NAMES = {str: "text", bool: "true or false", int: "a whole number",
               float: "a number"}  # fmt: skip
