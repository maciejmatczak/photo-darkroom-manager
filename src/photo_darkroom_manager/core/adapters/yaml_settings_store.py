"""SettingsStore as a YAML file: ``config.yaml`` in the user's config folder.

The file maps each setting's name to its value, as the user may also
write it by hand::

    darkroom: D:/Photos/darkroom
    showroom: //nas/photos
    archive: //nas/archive
    cull_command: '"C:/Program Files/FastRawViewer.exe" "{folder}"'

Settings are read and written field by field from ``Settings`` itself, so
a new setting of a known kind (a path, text, a number, a yes/no, a choice,
or a value object around one of those) needs no change here. A folder is
read as a full path: ``~`` expanded, a relative path taken from the
current folder.

Promises: ``save`` keeps the keys of the file it does not own (such as a
client's ``log_level``) and leaves out settings at their default, so the
file stays the one written before this store existed; ``load`` ignores
keys it does not know, gives a missing optional setting its default, and
refuses the rest with ``SettingsUnreadable``, naming each key at fault.
"""

from __future__ import annotations

import dataclasses
import types
from enum import Enum
from pathlib import Path
from typing import Any, Union, get_args, get_origin, get_type_hints

import structlog
import yaml

from photo_darkroom_manager.core.domain.settings import Settings
from photo_darkroom_manager.core.ports.settings_store import FILE, SettingsUnreadable

__all__ = ["FILE_NAME", "YamlSettingsStore", "read_mapping", "write_mapping"]

log = structlog.get_logger(__name__)

FILE_NAME = "config.yaml"
"""The settings file's name in its folder."""

_SCALARS: tuple[type, ...] = (str, bool, int, float)


class YamlSettingsStore:
    """Keeps the settings in ``config.yaml`` in *folder*.

    Args:
        folder: The user's config folder; created on the first save.
    """

    def __init__(self, folder: Path) -> None:
        self.file = folder / FILE_NAME

    def load(self) -> Settings | None:
        """The settings in the file; ``None`` when there is no file.

        Raises:
            SettingsUnreadable: The file cannot be read, is not a mapping,
                lacks a required setting or holds a value of the wrong kind.
        """
        data = read_mapping(self.file)
        if data is None:
            return None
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

    def save(self, settings: Settings) -> None:
        """Write *settings* to the file, keeping the keys it does not own.

        Raises:
            OSError: The folder or the file cannot be written.
        """
        try:
            data = read_mapping(self.file) or {}
        except SettingsUnreadable:
            data = {}  # a broken file is replaced, not merged
        for field, _kind in _fields():
            value = getattr(settings, field.name)
            if not _required(field) and value == field.default:
                data.pop(field.name, None)
            else:
                data[field.name] = _to_yaml(value)
        write_mapping(self.file, data)
        log.info("settings_saved", file=str(self.file))


def read_mapping(file: Path) -> dict[str, object] | None:
    """The keys and values in the YAML *file*; ``None`` when it does not exist.

    An empty file is an empty mapping.

    Raises:
        SettingsUnreadable: The file cannot be read, is not YAML, or holds
            something other than a mapping; the problem is under ``FILE``.
    """
    if not file.exists():
        return None
    try:
        data = yaml.safe_load(file.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        raise SettingsUnreadable({FILE: f"cannot read {file}: {error}"}) from None
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise SettingsUnreadable({FILE: "file must contain a mapping of keys"})
    return {str(key): value for key, value in data.items()}


def write_mapping(file: Path, data: dict[str, object]) -> None:
    """Write *data* to the YAML *file*, creating its folder.

    Raises:
        OSError: The folder or the file cannot be written.
    """
    file.parent.mkdir(parents=True, exist_ok=True)
    with open(file, "w", encoding="utf-8") as stream:
        yaml.safe_dump(data, stream, default_flow_style=False)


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
        return Path(value).expanduser().resolve()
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
