"""The settings: the three areas, the two commands, the transfer and the
user's devices, and when they are good enough to run.

Also what a typed setting means (``SettingTexts``): outer spaces are
dropped, a folder also loses the quotes around a pasted path, and a folder
must be a full path (``~`` allowed).

Promises: ``problems`` names every setting that stops the core from
running and why: areas that are the same folder or inside one another,
a darkroom that is not a reachable folder, a transfer the app cannot carry out
(``unavailable``), and devices that cannot be read: guessing them would work
in folders that are not a device's. An unreachable showroom or
archive is not a problem here: only the use cases that need it refuse
(``AreaUnreachable``).

Nothing here looks at the showroom or the archive unless a use case needs
them: a network folder that is off can take most of a minute to answer.
``overlaps`` compares them by their paths, and follows links only for the
darkroom. A showroom or archive that is a link into the darkroom is found
when it is used (``require_apart_from_darkroom``). ``problems`` reads the
darkroom and changes nothing.
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from enum import Enum
from pathlib import Path

from photo_darkroom_manager.core.domain.command_template import CommandTemplate
from photo_darkroom_manager.core.domain.device_names import DeviceNames
from photo_darkroom_manager.core.domain.refusal import Refusal

__all__ = [
    "AREAS",
    "AreaUnreachable",
    "AreasOverlap",
    "NotReady",
    "SettingTexts",
    "SettingUnavailable",
    "Settings",
    "SettingsNotWritten",
    "TransferKind",
    "folder_from_text",
    "overlapping_areas",
    "require_apart_from_darkroom",
    "require_reachable",
    "same_folder",
    "text_without_spaces",
]

AREAS = ("darkroom", "showroom", "archive")
"""The settings that are areas, in the order problems are reported."""


class TransferKind(Enum):
    """How files are carried into another area."""

    BUILTIN = "builtin"
    """Copied, checked and swapped in by the app itself."""
    RCLONE = "rclone"


class AreasOverlap(Refusal):
    """Two areas are the same folder, or one is inside another."""

    def __init__(self, problems: Mapping[str, str]) -> None:
        super().__init__("; ".join(f"{k}: {v}" for k, v in problems.items()))
        self.problems = dict(problems)


class SettingUnavailable(Refusal):
    """A setting asks for something this version of the app cannot do."""

    def __init__(self, problems: Mapping[str, str]) -> None:
        super().__init__("; ".join(f"{k}: {v}" for k, v in problems.items()))
        self.problems = dict(problems)


class SettingsNotWritten(Refusal):
    """The settings could not be written, so nothing else was done either; the
    message is the system's."""


class AreaUnreachable(Refusal):
    """An area a use case needs is not a reachable folder now (a NAS offline)."""

    def __init__(self, area: str, path: Path) -> None:
        super().__init__(f"the {area} is not reachable: {path}")
        self.area = area
        self.path = path


def require_reachable(area: str, root: Path) -> None:
    """Refuse a use case that needs *area*, at *root*, when it is not a folder
    now; called when the use case is asked, never when menus are drawn.

    Raises:
        AreaUnreachable: *root* is missing, not a folder, or the system will
            not say (a network drive that refuses).
    """
    try:
        reachable = root.is_dir()
    except OSError:
        reachable = False
    if not reachable:
        raise AreaUnreachable(area, root)


def require_apart_from_darkroom(area: str, root: Path, darkroom: Path) -> None:
    """Refuse a use case that moves files into *area* when it is really the
    darkroom, is inside it or holds it, links followed.

    Raises:
        AreasOverlap: It does; files moved there would stay in the darkroom.
    """
    found = _overlaps_of({"darkroom": darkroom.resolve(), area: root.resolve()})
    if found:
        problems = {name: f"really {why}" for name, why in found.items()}
        raise AreasOverlap(problems)


def overlapping_areas(areas: Mapping[str, Path]) -> dict[str, str]:
    """The areas that are the same folder as, or inside, an earlier one.

    Args:
        areas: The areas known, by name, each a full path; any may be missing.

    Looks at the disk only for the darkroom, when it is there: its links are
    followed. The others are compared by their paths alone.
    """
    spelled = {name: Path(os.path.normpath(path)) for name, path in areas.items()}
    found = _overlaps_of(spelled)
    darkroom = areas.get("darkroom")
    if darkroom is not None and _is_folder(darkroom):
        for name, why in _overlaps_of(
            spelled | {"darkroom": darkroom.resolve()}
        ).items():
            found.setdefault(name, why)
    return found


def _overlaps_of(areas: Mapping[str, Path]) -> dict[str, str]:
    found: dict[str, str] = {}
    ordered = [(name, areas[name]) for name in AREAS if name in areas]
    for i, (name, path) in enumerate(ordered):
        for other, other_path in ordered[:i]:
            if path == other_path:
                found.setdefault(name, f"the same folder as the {other}")
            elif path.is_relative_to(other_path):
                found.setdefault(name, f"inside the {other}")
            elif other_path.is_relative_to(path):
                found.setdefault(other, f"inside the {name}")
    return found


def _is_folder(path: Path) -> bool:
    try:
        return path.is_dir()
    except (OSError, ValueError):
        return False


def same_folder(one: Path, other: Path) -> bool:
    """Whether two full paths are spelled for one folder: as the system
    compares them, links not followed."""
    return os.path.normcase(os.path.normpath(one)) == os.path.normcase(
        os.path.normpath(other)
    )


def text_without_spaces(text: str) -> str:
    """A setting's text as it is kept: without outer spaces."""
    return text.strip()


def folder_from_text(text: str) -> Path:
    """The folder typed as *text*; ``~`` is the user's home.

    Quotes around the whole path, as a file manager's "copy as path" gives,
    and outer spaces are dropped. Nothing on the disk is read.

    Raises:
        ValueError: Nothing was typed, or it is not a full path; the message
            says so in words for the user.
    """
    typed = text.strip()
    if len(typed) > 1 and typed[0] == typed[-1] and typed[0] in "\"'":
        typed = typed[1:-1].strip()
    if not typed:
        raise ValueError("Enter the folder's full path.")
    try:
        folder = Path(typed).expanduser()
    except RuntimeError:  # a ~name that is nobody
        folder = Path(typed)
    if "\0" in typed or not folder.is_absolute():
        raise ValueError(
            "Write the full path, from the drive or the root, or starting with ~."
        )
    return folder


@dataclass(frozen=True)
class SettingTexts:
    """The settings as text: as a form holds them, and as the file does."""

    darkroom: str = ""
    showroom: str = ""
    archive: str = ""
    cull_command: str = ""
    edit_command: str = ""
    transfer: str = "builtin"
    devices: str = ""


class NotReady(Refusal):
    """The settings are not good enough for what was asked; nothing changed."""

    def __init__(self, problems: Mapping[str, str]) -> None:
        super().__init__("; ".join(f"{k}: {v}" for k, v in problems.items()))
        self.problems = dict(problems)


@dataclass(frozen=True)
class Settings:
    """What the core needs to know from the user.

    Args:
        darkroom: The darkroom folder, a full path.
        showroom: The showroom folder, a full path.
        archive: The archive folder, a full path.
        cull_command: How to open a folder for culling; ``None``: disabled.
        edit_command: How to open a folder for editing; ``None``: disabled.
        transfer: How files are carried into the showroom and archive.
        devices: The devices the user has, the main one first; they decide
            which folders in a batch are a device's. ``None``: not said, and
            every one is.
    """

    darkroom: Path
    showroom: Path
    archive: Path
    cull_command: CommandTemplate | None = None
    edit_command: CommandTemplate | None = None
    transfer: TransferKind = TransferKind.BUILTIN
    devices: DeviceNames | None = None

    def overlaps(self) -> dict[str, str]:
        """The areas that are the same folder as, or inside, an earlier one;
        see ``overlapping_areas``."""
        return overlapping_areas({name: getattr(self, name) for name in AREAS})

    def with_devices_added(self, devices: Iterable[str]) -> Settings:
        """These settings with *devices* among the user's; unchanged when they
        are all there, or when the user names no devices: a first name in the
        list would turn the folders of all others into project folders.

        Raises:
            InvalidName: A name, stored or new, cannot be a device's.
        """
        if self.devices is None or not self.devices.names:
            return self
        added = self.devices.with_added(devices)
        if added.names == self.devices.names:
            return self
        return replace(self, devices=added)

    def unavailable(self) -> dict[str, str]:
        """The settings that ask for something the app cannot do yet."""
        # Remove this check when the rclone adapter exists (dev/todo.md).
        if self.transfer is TransferKind.RCLONE:
            return {"transfer": "rclone is not built yet; set transfer to builtin"}
        return {}

    def problems(self) -> dict[str, str]:
        """Every setting that stops the core from running, with why."""
        found = self.overlaps()
        if "darkroom" not in found and not _is_folder(self.darkroom):
            there = os.path.exists(self.darkroom)
            found["darkroom"] = (
                f"not a folder: {self.darkroom}"
                if there
                else f"folder does not exist: {self.darkroom}"
            )
        if self.devices is not None and (wrong := self.devices.problem()):
            found["devices"] = wrong
        found |= self.unavailable()
        order = (*AREAS, "devices", "transfer")
        return {name: found[name] for name in order if name in found}
