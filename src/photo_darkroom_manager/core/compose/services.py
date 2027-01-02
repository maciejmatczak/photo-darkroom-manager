"""The services for the settings that hold now.

``build_services`` wires the domain services, the adapters and the
application services for one version of the settings, and alone decides
which use case plans which change. ``CurrentServices`` holds the last ones
built and asks for the stored settings each time they are wanted.

Promises: what is handed out is for the settings stored at that moment,
whoever stored them, and stays usable by who got it. Settings that fail
``Settings.problems`` build nothing; settings that are the same as before are
not checked again, so a darkroom that goes missing is for the use cases to
refuse.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from photo_darkroom_manager.core.adapters.builtin_transfer import BuiltinTransfer
from photo_darkroom_manager.core.adapters.file_run_log import FileRunLog
from photo_darkroom_manager.core.adapters.os_external_apps import OsExternalApps
from photo_darkroom_manager.core.application.archiving import Archiving
from photo_darkroom_manager.core.application.jobs import Planner
from photo_darkroom_manager.core.application.opening import Opening
from photo_darkroom_manager.core.application.overview import Overview
from photo_darkroom_manager.core.application.publishing import Publishing
from photo_darkroom_manager.core.application.renaming import Renaming
from photo_darkroom_manager.core.application.setting_up import SettingUp
from photo_darkroom_manager.core.application.showroom_and_archive import (
    ShowroomAndArchive,
)
from photo_darkroom_manager.core.application.starting_batch import (
    KnownDevices,
    StartingBatch,
)
from photo_darkroom_manager.core.application.tidying import Tidying
from photo_darkroom_manager.core.domain.archive import Archive
from photo_darkroom_manager.core.domain.changes import (
    AddDevices,
    Change,
    NewBatch,
    Publish,
    Rename,
    Tidy,
)
from photo_darkroom_manager.core.domain.changes import (
    Archive as ArchiveChange,
)
from photo_darkroom_manager.core.domain.darkroom import Darkroom
from photo_darkroom_manager.core.domain.publish_recipe import PublishRecipe
from photo_darkroom_manager.core.domain.runs import Planned
from photo_darkroom_manager.core.domain.settings import (
    NotReady,
    Settings,
    TransferKind,
)
from photo_darkroom_manager.core.domain.showroom import Showroom
from photo_darkroom_manager.core.domain.tidy_recipe import TidyRecipe
from photo_darkroom_manager.core.ports.settings_store import (
    SettingsStore,
    SettingsUnreadable,
)

__all__ = ["CurrentServices", "Services", "build_services"]


@dataclass(frozen=True)
class Services:
    """The use cases for one version of the settings."""

    overview: Overview
    devices: tuple[str, ...]
    """The user's devices; empty when they named none."""
    opening: Opening
    showroom_and_archive: ShowroomAndArchive
    known_devices: Callable[[], KnownDevices]
    planner: Planner
    """Plans a change with the use case for it."""


def build_services(
    settings: Settings, store: SettingsStore, run_logs: Path
) -> Services:
    """The services for *settings*.

    Args:
        settings: The settings to work with.
        store: Where they are kept, and new devices are stored.
        run_logs: Where each run's record goes.

    Raises:
        NotReady: *settings* have problems; nothing was built.
    """
    if problems := settings.problems():
        raise NotReady(problems)
    devices = settings.devices.names if settings.devices else ()
    darkroom = Darkroom(settings.darkroom, devices)
    showroom = Showroom(settings.showroom)
    archive = Archive(settings.archive)
    recipe = TidyRecipe(darkroom)
    publish_recipe = PublishRecipe(darkroom, showroom)

    transfer = _transfer_for(settings)
    run_log = FileRunLog(run_logs)
    apps = OsExternalApps()
    starting_batch = StartingBatch(darkroom, store)

    return Services(
        overview=Overview(
            darkroom,
            recipe,
            culling=settings.cull_command is not None,
            editing=settings.edit_command is not None,
        ),
        devices=devices,
        opening=Opening(
            darkroom,
            apps,
            settings.cull_command,
            settings.edit_command,
            showroom,
            archive,
        ),
        showroom_and_archive=ShowroomAndArchive(darkroom, showroom, archive),
        known_devices=starting_batch.known_devices,
        planner=_planner(
            Tidying(darkroom, recipe, transfer, run_log),
            Publishing(darkroom, showroom, publish_recipe, transfer, run_log),
            Archiving(darkroom, archive, transfer, run_log),
            Renaming(darkroom),
            starting_batch,
        ),
    )


class CurrentServices:
    """The services of the settings that hold now. May be used from any thread.

    Args:
        setup: Reads the stored settings.
        store: Where they are kept, and new devices are stored.
        run_logs: Where each run's record goes.
    """

    def __init__(self, setup: SettingUp, store: SettingsStore, run_logs: Path) -> None:
        self._setup = setup
        self._store = store
        self._run_logs = run_logs
        self._lock = threading.Lock()
        """Held from reading the settings until their services are kept."""
        self._built: tuple[Settings, Services] | None = None

    @property
    def darkroom_in_use(self) -> Path | None:
        """The darkroom of the services handed out last; ``None``: none."""
        built = self._built
        return built[0].darkroom if built else None

    def services(self) -> Services:
        """The services for the settings stored now.

        Raises:
            NotReady: There are no settings, they cannot be read, or they
                have problems.
        """
        with self._lock:
            try:
                settings = self._setup.current()
            except SettingsUnreadable as unreadable:
                self._built = None
                raise NotReady(unreadable.problems) from None
            if settings is None:
                self._built = None
                raise NotReady({"settings": "not set up yet"})
            if self._built is None or self._built[0] != settings:
                self._built = None
                built = build_services(settings, self._store, self._run_logs)
                self._built = (settings, built)
            return self._built[1]


def _planner(
    tidying: Tidying,
    publishing: Publishing,
    archiving: Archiving,
    renaming: Renaming,
    starting_batch: StartingBatch,
) -> Planner:
    """Which use case plans which change."""

    def plan(change: Change, cancelled: Callable[[], bool]) -> Planned[Any, Any]:
        match change:
            case Tidy():
                return tidying.plan(change)
            case Publish():
                return publishing.plan(change, cancelled)
            case ArchiveChange():
                return archiving.plan(change, cancelled)
            case Rename():
                return renaming.plan(change)
            case NewBatch() | AddDevices():
                return starting_batch.plan(change)

    return plan


def _transfer_for(settings: Settings) -> BuiltinTransfer:
    if settings.transfer is TransferKind.RCLONE:
        # The adapter is still to be written (dev/todo.md).
        raise NotImplementedError("the rclone transfer is not built yet")
    return BuiltinTransfer()
