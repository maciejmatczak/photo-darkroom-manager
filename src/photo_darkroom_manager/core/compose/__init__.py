"""The composition root: the one place that knows every concrete class.

``build_core`` wires the domain services, the adapters and the application
services for one version of the settings; ``open_setup`` builds the one use
case that works before there are settings. ``logging`` sets up the app log, and
``app_folders`` decides where the app keeps its own files.

Promises: ``build_core`` refuses settings that fail ``Settings.problems``
with ``NotReady`` before building anything; one ``RunLock`` is given to
every command use case, so changing runs never overlap, across processes
too; new devices are stored where the given ``SettingUp`` keeps the settings.
A ``Core`` holds no state of its own: dropping it releases everything, and a
change of settings builds a new one.

May import everything inside the core; only the front door imports this
package. Production wiring only: no hooks for test fakes.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from photo_darkroom_manager.core.adapters.builtin_transfer import BuiltinTransfer
from photo_darkroom_manager.core.adapters.file_run_log import FileRunLog
from photo_darkroom_manager.core.adapters.os_external_apps import OsExternalApps
from photo_darkroom_manager.core.adapters.yaml_settings_store import YamlSettingsStore
from photo_darkroom_manager.core.application.archiving import Archiving
from photo_darkroom_manager.core.application.opening import Opening
from photo_darkroom_manager.core.application.overview import Overview
from photo_darkroom_manager.core.application.publishing import Publishing
from photo_darkroom_manager.core.application.renaming import Renaming
from photo_darkroom_manager.core.application.run_status import RunStatus
from photo_darkroom_manager.core.application.setting_up import SettingUp
from photo_darkroom_manager.core.application.starting_batch import StartingBatch
from photo_darkroom_manager.core.application.tidying import Tidying
from photo_darkroom_manager.core.application.whereabouts import Whereabouts
from photo_darkroom_manager.core.compose.app_folders import (
    data_folder,
    logs_folder,
    settings_folder,
)
from photo_darkroom_manager.core.domain.archive import Archive
from photo_darkroom_manager.core.domain.darkroom import Darkroom
from photo_darkroom_manager.core.domain.publish_recipe import PublishRecipe
from photo_darkroom_manager.core.domain.settings import (
    NotReady,
    Settings,
    TransferKind,
)
from photo_darkroom_manager.core.domain.showroom import Showroom
from photo_darkroom_manager.core.domain.tidy_recipe import TidyRecipe
from photo_darkroom_manager.core.filesystem.run_lock import RunLock

__all__ = ["Core", "build_core", "open_setup"]


@dataclass(frozen=True)
class Core:
    """What ``build_core`` hands a client: the application services."""

    tidying: Tidying
    publishing: Publishing
    archiving: Archiving
    renaming: Renaming
    starting_batch: StartingBatch
    overview: Overview
    opening: Opening
    whereabouts: Whereabouts
    run_status: RunStatus


def open_setup(
    config_dir: Path | None = None, data_dir: Path | None = None
) -> SettingUp:
    """The use case that reads, checks and stores the settings.

    Args:
        config_dir: The folder holding the settings file; the app's settings
            folder (``app_folders``) when not given.
        data_dir: Where the run lock is kept, as for ``build_core``.
    """
    store = YamlSettingsStore(config_dir or settings_folder())
    return SettingUp(store, RunLock(data_dir or data_folder()))


def build_core(
    settings: Settings,
    setup: SettingUp,
    log_dir: Path | None = None,
    data_dir: Path | None = None,
) -> Core:
    """The core for *settings*.

    Args:
        settings: Settings that pass ``Settings.problems``.
        setup: Where *settings* are kept, and new devices are stored.
        log_dir: Where each run's record goes; ``runs`` under the app's
            logs folder (``app_folders``) when not given.
        data_dir: Where the run lock is kept; the app's data folder when not
            given.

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
    run_log = FileRunLog(log_dir or logs_folder() / "runs")
    apps = OsExternalApps()
    run_lock = RunLock(data_dir or data_folder())

    return Core(
        tidying=Tidying(darkroom, recipe, transfer, run_log, run_lock),
        publishing=Publishing(
            darkroom, showroom, publish_recipe, transfer, run_log, run_lock
        ),
        archiving=Archiving(darkroom, archive, transfer, run_log, run_lock),
        renaming=Renaming(darkroom, run_lock),
        starting_batch=StartingBatch(darkroom, setup.settings_store, run_lock),
        overview=Overview(
            darkroom,
            recipe,
            culling=settings.cull_command is not None,
            editing=settings.edit_command is not None,
        ),
        opening=Opening(
            darkroom,
            apps,
            settings.cull_command,
            settings.edit_command,
            showroom,
            archive,
        ),
        whereabouts=Whereabouts(darkroom, showroom, archive),
        run_status=RunStatus(run_lock),
    )


def _transfer_for(settings: Settings) -> BuiltinTransfer:
    if settings.transfer is TransferKind.RCLONE:
        # The adapter is still to be written (dev/todo.md).
        raise NotImplementedError("the rclone transfer is not built yet")
    return BuiltinTransfer()
