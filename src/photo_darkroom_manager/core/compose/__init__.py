"""The composition root: ``Core``, the one way into the app's logic.

``open_core`` puts it together. A ``Core`` lives as long as its program, also
before the app is set up, and holds all that is remembered: which settings
hold now, the darkroom as known, and the jobs. The services it works with are
built in ``services`` for one version of the settings; ``logging`` sets up the
app log, and ``app_folders`` decides where the app keeps its own files.

Promises: opening reads nothing, starts no thread and creates no file or
folder, and never fails because of the settings. What needs settings that are
good enough refuses with ``NotReady`` otherwise, and uses the ones stored at
that moment, whoever stored them. Every change goes through ``Jobs``, so
changing runs never overlap, across processes too; a job plans after it has
the turn, which saving the settings takes too, so it works with the settings
that hold while it runs. A job that changed things has brought the known
darkroom up to date before it shows as ended.

May import everything inside the core; only the front door imports this
package. Production wiring only: no hooks for test fakes.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

from photo_darkroom_manager.core.adapters.yaml_settings_store import YamlSettingsStore
from photo_darkroom_manager.core.application.jobs import Job, Jobs
from photo_darkroom_manager.core.application.known_darkroom import KnownDarkroom
from photo_darkroom_manager.core.application.opening import Opening
from photo_darkroom_manager.core.application.setting_up import SettingUp
from photo_darkroom_manager.core.application.starting_batch import KnownDevices
from photo_darkroom_manager.core.application.whereabouts import Whereabouts
from photo_darkroom_manager.core.compose.app_folders import (
    data_folder,
    logs_folder,
    settings_folder,
)
from photo_darkroom_manager.core.compose.services import CurrentServices
from photo_darkroom_manager.core.domain.changes import Change
from photo_darkroom_manager.core.domain.fingerprint import Fingerprint
from photo_darkroom_manager.core.domain.runs import OnClash, Planned
from photo_darkroom_manager.core.filesystem.run_lock import RunLock
from photo_darkroom_manager.core.ports.settings_store import SettingsUnreadable

__all__ = ["Core", "open_core"]


class Core:
    """The app's logic, as a client uses it; ``open_core`` makes it.

    Attributes:
        settings: Reads, checks and stores the settings; works before the app
            is set up.
        darkroom: The darkroom as known, and reading it again.
        jobs: The changes under way and ended: to read, wait for and stop.

    A change is previewed with ``preview``, and carried out as a job with
    ``start_job``. Every other use needs settings that are good enough.
    """

    def __init__(self, config_dir: Path, data_dir: Path, log_dir: Path) -> None:
        store = YamlSettingsStore(config_dir)
        run_lock = RunLock(data_dir)
        self.settings = SettingUp(
            store,
            run_lock,
            when_changed=lambda: self.darkroom.forget(),
            darkroom_in_use=lambda: self._current.darkroom_in_use,
        )
        self._current = CurrentServices(self.settings, store, log_dir)
        self.darkroom = KnownDarkroom(
            lambda path: self._current.services().overview.folder(path),
            check=self._current.services,
            actions=lambda: self._current.services().overview.actions,
        )
        self.jobs = Jobs(run_lock)

    def preview(self, change: Change) -> Any:
        """What *change* would do, as the preview of its kind; nothing changes.

        Raises:
            NotReady: The settings are not good enough.
            Refusal: It cannot be done as asked.
            OSError: A folder or file it needs cannot be read.
        """
        return self._plan(change, lambda: False).preview

    def start_job(
        self, change: Change, agreed: Fingerprint, on_clash: OnClash = OnClash.STOP
    ) -> Job:
        """Carry out *change* as a job, if its plan is still the one *agreed*.

        See ``Jobs.start``.

        Raises:
            NotReady: The settings are not good enough.
        """
        self._current.services()  # refused here, not by a job that begins
        return self.jobs.start(change, agreed, on_clash, self._plan, self._after_job)

    def known_devices(self) -> KnownDevices:
        """The devices a batch can be started for.

        Raises:
            NotReady: The settings are not good enough.
        """
        return self._current.services().known_devices()

    @property
    def opening(self) -> Opening:
        """Opens folders and files in other programs, with the settings of now.

        Raises:
            NotReady: The settings are not good enough.
        """
        return self._current.services().opening

    @property
    def whereabouts(self) -> Whereabouts:
        """Finds the batches in the showroom and archive of now.

        Raises:
            NotReady: The settings are not good enough.
        """
        return self._current.services().whereabouts

    def close(self) -> None:
        """Start no job any more, stop what runs between two files, and return
        when it has ended. Reading goes on working."""
        self.jobs.close()

    def _plan(self, change: Change, cancelled: Callable[[], bool]) -> Planned[Any, Any]:
        return self._current.services().planner(change, cancelled)

    def _after_job(self, job: Job) -> None:
        """Runs on the job's thread, before it gives the turn back."""
        joined = bool(getattr(job.report, "joins_settings", ()))
        # New devices change what folders are; without a report, anything may
        # have changed.
        if joined or job.report is None:
            self.darkroom.forget()
        else:
            self.darkroom.update(job.changed)
        # A new batch stores devices; that is told before the job ends.
        with contextlib.suppress(SettingsUnreadable):
            self.settings.current()


def open_core(
    config_dir: Path | None = None,
    data_dir: Path | None = None,
    log_dir: Path | None = None,
) -> Core:
    """The core of this program, set up or not.

    Args:
        config_dir: The folder holding the settings file; the app's settings
            folder (``app_folders``) when not given.
        data_dir: Where the run lock is kept; the app's data folder when not
            given.
        log_dir: Where each run's record goes; ``runs`` under the app's logs
            folder when not given.
    """
    return Core(
        config_dir or settings_folder(),
        data_dir or data_folder(),
        log_dir or logs_folder() / "runs",
    )
