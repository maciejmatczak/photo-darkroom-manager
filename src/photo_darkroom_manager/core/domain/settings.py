"""The settings: the three areas, the two commands and the transfer, and
when they are good enough to run.

Promises: ``problems`` names every setting that stops the core from
running and why: areas that are the same folder or inside one another,
a darkroom that is not a reachable folder, and a transfer the app cannot
carry out (``unavailable``). An unreachable showroom or
archive is not a problem here: only the use cases that need it refuse
(``AreaUnreachable``). ``problems`` reads the disk and changes nothing.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from photo_darkroom_manager.core.domain.command_template import CommandTemplate
from photo_darkroom_manager.core.domain.refusal import Refusal

__all__ = [
    "AREAS",
    "AreaUnreachable",
    "AreasOverlap",
    "NotReady",
    "SettingUnavailable",
    "Settings",
    "TransferKind",
    "require_reachable",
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


class NotReady(Refusal):
    """Settings with problems were given to build the core; nothing was built."""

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
    """

    darkroom: Path
    showroom: Path
    archive: Path
    cull_command: CommandTemplate | None = None
    edit_command: CommandTemplate | None = None
    transfer: TransferKind = TransferKind.BUILTIN

    def overlaps(self) -> dict[str, str]:
        """The areas that are the same folder as, or inside, an earlier one."""
        found: dict[str, str] = {}
        areas = [(name, getattr(self, name).resolve()) for name in AREAS]
        for i, (name, path) in enumerate(areas):
            for other, other_path in areas[:i]:
                if path == other_path:
                    found.setdefault(name, f"the same folder as the {other}")
                elif path.is_relative_to(other_path):
                    found.setdefault(name, f"inside the {other}")
                elif other_path.is_relative_to(path):
                    found.setdefault(other, f"inside the {name}")
        return found

    def unavailable(self) -> dict[str, str]:
        """The settings that ask for something the app cannot do yet."""
        # Remove this check when the rclone adapter exists (TODO.md).
        if self.transfer is TransferKind.RCLONE:
            return {"transfer": "rclone is not built yet; set transfer to builtin"}
        return {}

    def problems(self) -> dict[str, str]:
        """Every setting that stops the core from running, with why."""
        found = self.overlaps()
        if "darkroom" not in found:
            if not self.darkroom.exists():
                found["darkroom"] = f"folder does not exist: {self.darkroom}"
            elif not self.darkroom.is_dir():
                found["darkroom"] = f"not a folder: {self.darkroom}"
        found |= self.unavailable()
        return {name: found[name] for name in (*AREAS, "transfer") if name in found}
