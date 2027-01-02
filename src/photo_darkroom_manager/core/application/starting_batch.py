"""Starting a batch: making its folder, with a folder for each device.

What the user asked for is a date, maybe a title, and one device or more; with
no device named it is their main one. The folders that are missing are made:
for a batch that is not there yet the batch and every device's folder, for one
that is there only the new devices'. So adding a device to a batch is the same
request; a batch that is there can also be named by its path
(``prepare_adding``, ``run_adding``). Each new device folder gets its
``PUBLISH``. A device's name that is a known one's, ignoring case, is that
device, spelled as on disk; any other is a new device, and the user is asked
first, as it may be a typing mistake. When the user has named their devices in
the settings, those are the known ones, and a new one must join them, or its
folder would be a project folder. The user is asked too before a batch that
exists gets a device: the name may have been taken for a free one.

Promises: ``prepare`` changes nothing; it refuses a name that cannot be
a batch's or a device's, or an empty list of devices (``InvalidName``), no
device named while there is no main one (``NoMainDevice``), and a file
where a folder must go (``NameTaken``), names compared ignoring case.
``run`` holds the run lock, plans again under it, and refuses with
``PlanChanged`` before changing anything when the plan is not the one
agreed. It stores new devices in the stored settings, read afresh, before it
makes any folder: a run cut off in between leaves a spare name, never a
device's folder that is a project folder. Settings that cannot be read or
written stop it before anything changes (``SettingsUnreadable``,
``SettingsNotWritten``). Asking for what is there already changes nothing.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import structlog

from photo_darkroom_manager.core.domain.batch import (
    Batch,
    BatchDate,
    DeviceFolder,
    InvalidName,
)
from photo_darkroom_manager.core.domain.darkroom import Darkroom, NameTaken
from photo_darkroom_manager.core.domain.darkroom_path import DARKROOM, DarkroomPath
from photo_darkroom_manager.core.domain.device_names import DeviceNames
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint, fingerprint
from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.domain.runs import PlanChanged, exclusive
from photo_darkroom_manager.core.domain.settings import SettingsNotWritten
from photo_darkroom_manager.core.filesystem import folders
from photo_darkroom_manager.core.filesystem.names import find_same_name, name_key
from photo_darkroom_manager.core.filesystem.run_lock import RunLock
from photo_darkroom_manager.core.ports.settings_store import SettingsStore

__all__ = [
    "KnownDevices",
    "NewBatchPreview",
    "NewBatchReport",
    "NoMainDevice",
    "StartingBatch",
]

log = structlog.get_logger(__name__)

ACTION = "new_batch"
"""The name of a new batch run, in the run lock."""


class NoMainDevice(Refusal):
    """No device was named, and the user has no main one."""

    def __init__(self) -> None:
        super().__init__("no device is named, and there is no main device")


@dataclass(frozen=True)
class KnownDevices:
    """The devices a batch can be started for without naming a new one.

    Args:
        names: The user's devices in their order, or, when the user has named
            none, those found in the darkroom, by name.
        main: The user's main device; ``None`` when none is named.
    """

    names: tuple[str, ...]
    main: str | None


@dataclass(frozen=True)
class NewBatchPreview:
    """What starting a batch will do: the whole plan.

    Args:
        path: The batch: where it will be, or is.
        batch: What was asked.
        new_batch: True when the batch does not exist yet.
        devices: The devices asked for, each once, as spelled on disk.
        adds: Those of them that get a folder.
        new_devices: Those of them that are not one of the user's devices, or,
            when the user has named none, that no batch has yet.
        joins_settings: Those of ``new_devices`` that the devices in the
            settings will get: all, or none when the user has named none.
        fingerprint: Of what will be made; ``run`` needs it back.
        needs_confirmation: True when a new device would be made, or a batch
            that exists would get a device.
    """

    path: DarkroomPath
    batch: Batch
    new_batch: bool
    devices: tuple[str, ...]
    adds: tuple[str, ...]
    new_devices: tuple[str, ...]
    joins_settings: tuple[str, ...]
    fingerprint: Fingerprint
    needs_confirmation: bool

    @property
    def unchanged(self) -> bool:
        """True when the batch has every device asked for already."""
        return not self.adds


@dataclass(frozen=True)
class NewBatchReport:
    """What starting a batch did.

    Args:
        path: The batch.
        new_batch: True when it was made; else it was there.
        added: The devices that got a folder.
        joins_settings: The devices that joined the settings; when there are
            any, the core and what it has read are out of date.
        changed: The folder to read again: the batch, or the year when the
            batch is new, or the darkroom when the year is or devices joined
            the settings; none when nothing changed.
    """

    path: DarkroomPath
    new_batch: bool
    added: tuple[str, ...]
    joins_settings: tuple[str, ...]
    changed: tuple[DarkroomPath, ...]


class StartingBatch:
    """Starts batches in one darkroom, and adds devices to them.

    Args:
        darkroom: The darkroom: its batches, devices and layout.
        store: Keeps the settings, which new devices join.
        run_lock: Keeps changing runs from overlapping.
    """

    def __init__(
        self, darkroom: Darkroom, store: SettingsStore, run_lock: RunLock
    ) -> None:
        self.darkroom = darkroom
        self.settings_store = store
        self.run_lock = run_lock

    def known_devices(self) -> KnownDevices:
        """The devices to choose from."""
        if self.darkroom.devices:
            return KnownDevices(self.darkroom.devices, self.darkroom.devices[0])
        found: dict[str, str] = {}
        for batch in self.darkroom.batch_folders():
            for name in self.darkroom.devices_in(batch):
                found[name_key(name)] = name  # the newest batch's spelling stays
        return KnownDevices(tuple(sorted(found.values(), key=name_key)), None)

    def prepare(
        self,
        devices: Sequence[str] | None,
        date: BatchDate,
        title: str | None = None,
    ) -> NewBatchPreview:
        """What a batch on *date* for *devices* would need made; nothing
        changes. ``None`` for *devices* means the main device.

        Raises:
            NoMainDevice: *devices* is ``None`` and no main device is named.
            InvalidName: A device or the title cannot be part of a path, a
                device has the name of a darkroom folder or one that cannot
                join the settings, or *devices* is empty.
            NameTaken: A file is where the year, the batch or a device's
                folder must go.
            LinkedOutside: A folder on the way is a link leading out of the
                darkroom.
        """
        if devices is None:
            if not self.darkroom.devices:
                raise NoMainDevice
            devices = self.darkroom.devices[:1]
        batch = Batch.new(date, title)
        path = self.darkroom.spelled_as_on_disk(self.darkroom.path_for(batch))
        return self._preview(batch, path, devices)

    def prepare_adding(
        self, path: DarkroomPath, devices: Sequence[str]
    ) -> NewBatchPreview:
        """What the batch at *path* would need made for *devices*; nothing
        changes.

        Raises:
            NotABatch: *path* is not a batch.
            NoSuchFolder: There is no folder at *path*.
            InvalidName, NameTaken, LinkedOutside: As ``prepare``.
        """
        path = self.darkroom.spelled_as_on_disk(path)
        batch = self.darkroom.batch_at(path)
        self.darkroom.require_folder(path)
        return self._preview(batch, path, devices)

    def _preview(
        self, batch: Batch, path: DarkroomPath, devices: Sequence[str]
    ) -> NewBatchPreview:
        there = self.darkroom.devices_in(path)
        asked: list[str] = []
        new_devices: list[str] = []
        for typed in _each_once(devices):
            name = typed.strip()
            known = find_same_name(there, name) or self.darkroom.device_named(name)
            folder = DeviceFolder(batch, known or name)
            self.darkroom.path_for_device(folder)  # refuses the darkroom's own names
            # A project folder of this name becomes the new device's folder.
            device_path = self.darkroom.spelled_as_on_disk(
                DarkroomPath(path / folder.device)
            )
            self._refuse_file_in_the_way(device_path)
            self.darkroom.require_inside(device_path)
            asked.append(device_path.name)
            if known is None:
                new_devices.append(device_path.name)
        if not asked:
            raise InvalidName("device", "choose at least one device")
        new_batch = not self.darkroom.on_disk(path).is_dir()
        adds = tuple(name for name in asked if name not in there)
        joins = tuple(new_devices) if self.darkroom.devices else ()
        # Refuses a name that could not be stored with the others.
        DeviceNames(", ".join(self.darkroom.devices)).with_added(joins)
        return NewBatchPreview(
            path=path,
            batch=batch,
            new_batch=new_batch,
            devices=tuple(asked),
            adds=adds,
            new_devices=tuple(new_devices),
            joins_settings=joins,
            fingerprint=fingerprint(path, new_batch, adds, tuple(new_devices)),
            needs_confirmation=bool(new_devices or (adds and not new_batch)),
        )

    def run(
        self,
        devices: Sequence[str] | None,
        date: BatchDate,
        title: str | None,
        agreed: Fingerprint,
    ) -> NewBatchReport:
        """Make what the batch asked for lacks, as agreed, and have new devices
        join the settings.

        Raises:
            RunInProgress: Another changing run is going on.
            NoMainDevice, InvalidName, NameTaken, LinkedOutside: As
                ``prepare``.
            PlanChanged: The plan is no longer the one *agreed* to.
            SettingsUnreadable, SettingsNotWritten: A new device cannot join
                the settings; no folder was made.
            OSError: A folder could not be created; new devices are stored.
        """
        return self._run(lambda: self.prepare(devices, date, title), agreed)

    def run_adding(
        self, path: DarkroomPath, devices: Sequence[str], agreed: Fingerprint
    ) -> NewBatchReport:
        """Give the batch at *path* the devices it lacks, as agreed.

        Raises:
            NotABatch, NoSuchFolder: As ``prepare_adding``.
            RunInProgress, InvalidName, NameTaken, LinkedOutside, PlanChanged,
                SettingsUnreadable, SettingsNotWritten, OSError: As ``run``.
        """
        return self._run(lambda: self.prepare_adding(path, devices), agreed)

    def _run(
        self, prepare: Callable[[], NewBatchPreview], agreed: Fingerprint
    ) -> NewBatchReport:
        with exclusive(self.run_lock, ACTION):
            preview = prepare()
            if preview.fingerprint != agreed:
                raise PlanChanged(preview.path)
            if preview.unchanged:
                return NewBatchReport(preview.path, False, (), (), ())
            changed = self._changed(preview)
            if preview.joins_settings:
                self._store_devices(preview.joins_settings)
                changed = DARKROOM  # the name may be a folder's elsewhere
            for device in preview.adds:
                device_path = DarkroomPath(preview.path / device)
                for folder in self.darkroom.new_device_folders(device_path):
                    if not folder.is_dir():  # it may be a project folder till now
                        folders.create(folder)
        log.info(
            "new_batch",
            path=preview.path.as_posix(),
            new=preview.new_batch,
            added=list(preview.adds),
        )
        return NewBatchReport(
            preview.path,
            preview.new_batch,
            preview.adds,
            preview.joins_settings,
            (changed,),
        )

    def _store_devices(self, devices: tuple[str, ...]) -> None:
        """Have *devices* join the settings as they are stored now."""
        stored = self.settings_store.load()
        if stored is None:
            return
        added = stored.with_devices_added(devices)
        if added == stored:
            return
        try:
            self.settings_store.save(added)
        except OSError as error:
            raise SettingsNotWritten(error.strerror or str(error)) from error
        log.info("settings_stored")

    def _changed(self, preview: NewBatchPreview) -> DarkroomPath:
        if not preview.new_batch:
            return preview.path
        year = DarkroomPath(preview.path.parent)
        return year if self.darkroom.on_disk(year).is_dir() else DARKROOM

    def _refuse_file_in_the_way(self, path: DarkroomPath) -> None:
        """Refuse *path* when a file, not a folder, has its name or that of a
        folder above it."""
        folder = self.darkroom.root
        for depth, name in enumerate(path.parts, start=1):
            found = find_same_name(_names(folder), name)
            if found is None:
                return
            folder = folder / found
            if not folder.is_dir():
                taken = DarkroomPath(PurePosixPath(*path.parts[:depth]))
                raise NameTaken(taken, self.darkroom.id_of(folder))


def _each_once(devices: Iterable[str]) -> list[str]:
    """*devices* in order, without those that are the same name as another."""
    first: dict[str, str] = {}
    for device in devices:
        first.setdefault(name_key(device.strip()), device)
    return list(first.values())


def _names(folder: Path) -> list[str]:
    try:
        return [p.name for p in folder.iterdir()]
    except FileNotFoundError:
        return []
