"""The fingerprint: a short digest that proves a plan is still the one agreed.

Promises: equal values give equal fingerprints in any process and on any
system (paths are hashed with forward slashes, mappings and sets in a
fixed order); any change to a hashed field gives a different one, short of
a hash collision. Nothing here reads the disk.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from collections.abc import Mapping
from enum import Enum
from pathlib import PurePath
from typing import NewType

__all__ = ["Fingerprint", "fingerprint"]

Fingerprint = NewType("Fingerprint", str)
"""Twelve hex digits standing for a whole plan."""

_LENGTH = 12


def _plain(value: object) -> object:
    """*value* as JSON data: paths as POSIX text, dataclasses as dicts."""
    if isinstance(value, PurePath):
        return value.as_posix()
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            f.name: _plain(getattr(value, f.name)) for f in dataclasses.fields(value)
        }
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, set | frozenset):
        return sorted((_plain(v) for v in value), key=json.dumps)
    if isinstance(value, list | tuple):
        return [_plain(v) for v in value]
    if isinstance(value, Enum) and not isinstance(value, str | int):
        return f"{type(value).__name__}.{value.name}"
    if value is None or isinstance(value, bool | int | float | str):
        return value
    return str(value)


def fingerprint(*parts: object) -> Fingerprint:
    """The fingerprint of *parts*: paths, dataclasses, mappings, sequences,
    enums or plain values, nested in any way."""
    text = json.dumps(_plain(parts), sort_keys=True, separators=(",", ":"))
    return Fingerprint(hashlib.sha256(text.encode("utf-8")).hexdigest()[:_LENGTH])
