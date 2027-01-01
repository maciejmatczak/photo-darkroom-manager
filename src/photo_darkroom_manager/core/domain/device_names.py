"""The devices the user has, as one line of text: ``Camera, Phone, Drone``.

Owns how that line is read: names with commas between them, the first being
the main device. Spaces around a name are dropped, and so is an empty place,
as after a comma at the end.

Promises: a line either gives its names, each fit to be a device's folder in a
batch and none of them twice, or is refused with ``InvalidName``, which quotes
the name at fault and says why. Building one never fails, so a wrong line can
be kept and shown. Nothing here reads the disk.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from photo_darkroom_manager.core.domain.batch import (
    DEVICE_NAME_RULE,
    InvalidName,
    require_device_name,
)
from photo_darkroom_manager.core.domain.darkroom import is_reserved_name
from photo_darkroom_manager.core.filesystem.names import find_same_name

__all__ = ["DeviceNames"]


@dataclass(frozen=True)
class DeviceNames:
    """The user's devices, as they wrote them."""

    text: str

    @property
    def names(self) -> tuple[str, ...]:
        """Each device's name, the main device first; empty when none is given.

        Raises:
            InvalidName: A name cannot be a device's, or is there twice.
        """
        found: list[str] = []
        for name in filter(None, map(str.strip, self.text.split(","))):
            _require_fit(name)
            if (twice := find_same_name(found, name)) is not None:
                raise InvalidName("device", f'"{twice}" and "{name}" are the same name')
            found.append(name)
        return tuple(found)

    def problem(self) -> str | None:
        """Why the names cannot be used; ``None`` when they can."""
        try:
            _ = self.names
        except InvalidName as wrong:
            return str(wrong)
        return None

    def with_added(self, devices: Iterable[str]) -> DeviceNames:
        """These and *devices*, at the end; one that is there stays as it is.

        Raises:
            InvalidName: As ``names``, or one of *devices* cannot be added.
        """
        names = list(self.names)
        names += [name for name in devices if find_same_name(names, name) is None]
        added = DeviceNames(", ".join(names))
        if added.names != tuple(names):  # a comma in one would make it two
            raise InvalidName("device", "a device's name cannot have a comma in it")
        return added


def _require_fit(name: str) -> None:
    try:
        require_device_name(name)
        fits = not is_reserved_name(name)
    except InvalidName:
        fits = False
    if not fits:
        raise InvalidName("device", f'"{name}" cannot be used: {DEVICE_NAME_RULE}')
