"""What one device sees of the darkroom: the device filter.

Owns which folders a device's view holds and what it says of them: a batch and
the device's folder in it are one entry, which is the device's folder carrying
the batch (``FolderView.batch``); and which devices there are to choose from.

Promises: nothing of another device, and no project folder, is in a view. A
folder that is not recognised stays, as it may be anyone's. A batch without
the device is left out and counted as hidden, and a year with nothing left
goes. A batch or year that could not be read may hold the device's, so it
stays; on such a batch ``withheld_actions`` takes away what would reach other
devices. Sums are of what is left, so what is loose in a year or in the
darkroom is in none. A device's name matches by the same-name rule. Nothing
here reads the disk.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from photo_darkroom_manager.core.domain.folder_view import (
    Action,
    Counts,
    FolderKind,
    FolderView,
)
from photo_darkroom_manager.core.filesystem.names import (
    find_same_name,
    name_key,
    same_name,
)

__all__ = ["DeviceView", "devices_to_choose", "for_device", "withheld_actions"]

_REACH_EVERY_DEVICE = frozenset({Action.TIDY, Action.PUBLISH, Action.ARCHIVE})


@dataclass(frozen=True)
class DeviceView:
    """A folder as one device sees it.

    Args:
        folder: The view of it; ``None`` when nothing of it is the device's.
        found: How many batches in and below it have the device.
        hidden: How many are left out as they do not.
    """

    folder: FolderView | None
    found: int
    hidden: int


def for_device(folder: FolderView, device: str) -> DeviceView:
    """*folder*, a folder of the darkroom's tree, as *device* sees it. Of a
    device nobody has, that is an empty tree with every batch hidden."""
    found = hidden = 0

    def of_batch(batch: FolderView) -> FolderView | None:
        nonlocal found, hidden
        devices = {c.name: c for c in batch.children if c.kind is FolderKind.DEVICE}
        own = find_same_name(devices, device)
        if own is not None:
            found += 1
            return replace(devices[own], batch=batch.cut(1))
        if batch.here is None:  # it may have the device
            return replace(batch, batch=batch.cut(1))
        hidden += 1
        return None

    def of_level(level: FolderView) -> FolderView:
        """The darkroom or a year."""
        kept = tuple(
            seen for child in level.children if (seen := of(child)) is not None
        )
        return FolderView.of(
            level.path,
            level.kind,
            None if level.here is None else Counts(),
            children=kept,
            problem=level.problem,
        )

    def of(below: FolderView) -> FolderView | None:
        if below.kind is FolderKind.BATCH:
            return of_batch(below)
        if below.kind is FolderKind.YEAR:
            year = of_level(below)
            return year if year.children or year.problem else None
        return below

    if len(folder.path.parts) > 2:
        theirs = same_name(folder.path.parts[2], device)
        return DeviceView(folder if theirs else None, 0, 0)
    if folder.kind in (FolderKind.DARKROOM, FolderKind.YEAR):
        seen = of_level(folder)
    else:
        seen = of(folder)
    return DeviceView(seen, found, hidden)


def withheld_actions(folder: FolderView) -> frozenset[Action]:
    """What a device's view does not offer on *folder*, though its kind allows
    it: on a batch that stands in it without the device's folder, as that is
    not known, what would reach every device."""
    if folder.kind is FolderKind.BATCH and folder.batch is not None:
        return _REACH_EVERY_DEVICE
    return frozenset()


def devices_to_choose(darkroom: FolderView, named: Sequence[str]) -> tuple[str, ...]:
    """The devices a view can be of: *named*, the user's own, then any other
    with a folder in a batch, by name, as spelled in the newest batch."""
    known = {name_key(name) for name in named}
    found = {
        name_key(folder.name): folder.name
        for year in darkroom.children
        for batch in year.children
        if batch.kind is FolderKind.BATCH
        for folder in batch.children
        if folder.kind is FolderKind.DEVICE and name_key(folder.name) not in known
    }
    return (*named, *(found[key] for key in sorted(found)))
