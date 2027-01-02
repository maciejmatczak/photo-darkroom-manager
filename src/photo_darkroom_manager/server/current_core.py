"""The core for today's settings, or why there is none.

The core is built at the first request that finds the settings ready, and
kept until ``renew``: after settings are saved. Until there is one, the
settings are read again at each request, so a set up done elsewhere
(``darkroom config set``) is picked up.

``changing`` is the one gate for whatever must not happen during a save:
starting a run, creating and renaming a batch, and the save itself. A
change that takes the core inside it gets the core of the settings that
hold while it starts.

Every core built gets the same ``jobs``, and calls ``after_change`` after a
job that changed things.

Promises: asking changes nothing on disk. After ``renew`` no request gets
the old core, also one that was building it at that moment.

May import: ``photo_darkroom_manager.core`` (the front door only).
"""

from __future__ import annotations

import os
import threading
from collections.abc import Callable
from pathlib import Path

from photo_darkroom_manager.core import (
    Core,
    Job,
    Jobs,
    NotReady,
    SettingUp,
    SetupState,
    build_core,
    open_jobs,
    open_setup,
)

__all__ = ["CurrentCore"]


class CurrentCore:
    """The core the requests share.

    Args:
        setup: Where the settings come from; the app's own when not given.
        jobs: Runs the changes; the app's own when not given.
    """

    def __init__(
        self, setup: SettingUp | None = None, jobs: Jobs | None = None
    ) -> None:
        self.setup = setup or open_setup()
        self.jobs = jobs or open_jobs()
        self.after_change: Callable[[Job], None] = lambda job: None
        """What follows a job that changed things; the requests set it."""
        self.changing = threading.Lock()
        self._lock = threading.Lock()
        self._built: Core | None = None
        self._built_darkroom: Path | None = None
        self._generation = 0

    def setup_state(self) -> SetupState:
        """Whether the settings are good enough, and what is wrong if not."""
        return self.setup.state()

    def core(self) -> Core:
        """The core.

        Raises:
            NotReady: There are no settings, or they have problems.
        """
        while True:
            with self._lock:
                if self._built is not None:
                    return self._built
                generation = self._generation
            state = self.setup.state()
            settings = self.setup.current() if state.ready else None
            if settings is None:
                raise NotReady(state.problems or {"settings": "not set up yet"})
            core = build_core(
                settings,
                self.setup,
                jobs=self.jobs,
                after=lambda job: self.after_change(job),
            )
            with self._lock:
                if generation == self._generation:
                    if self._built is None:
                        self._built = core
                        self._built_darkroom = settings.darkroom
                    return self._built

    def renew(self, darkroom: Path | None = None) -> bool:
        """Drop the core: the next request builds one from the stored
        settings, whose darkroom is *darkroom*; not given when the darkroom
        cannot have changed.

        Returns:
            Whether that is another darkroom than the one in use, or none
            was in use.
        """
        with self._lock:
            before = self._built_darkroom
            self._generation += 1
            self._built = self._built_darkroom = None
        if darkroom is None:
            return False
        return before is None or not _same_folder(before, darkroom)


def _same_folder(one: Path, other: Path) -> bool:
    return os.path.normcase(os.path.normpath(one)) == os.path.normcase(
        os.path.normpath(other)
    )
