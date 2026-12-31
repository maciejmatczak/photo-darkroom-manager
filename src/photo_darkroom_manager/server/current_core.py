"""The core for today's settings, or why there is none.

The core is built at the first request that finds the settings ready, and
kept. Until then the settings are read again at each request, so a set up
done elsewhere (``darkroom config set``) is picked up. Rebuilding after the
settings change comes with the settings screen.

Promise: asking changes nothing on disk.

May import: ``photo_darkroom_manager.core`` (the front door only).
"""

from __future__ import annotations

from photo_darkroom_manager.core import (
    Core,
    NotReady,
    SettingUp,
    SetupState,
    build_core,
    open_setup,
)

__all__ = ["CurrentCore"]


class CurrentCore:
    """The core the requests share.

    Args:
        setup: Where the settings come from; the app's own when not given.
    """

    def __init__(self, setup: SettingUp | None = None) -> None:
        self._setup = setup or open_setup()
        self._built: Core | None = None

    def setup_state(self) -> SetupState:
        """Whether the settings are good enough, and what is wrong if not."""
        return self._setup.state()

    def core(self) -> Core:
        """The core.

        Raises:
            NotReady: There are no settings, or they have problems.
        """
        if self._built is None:
            state = self._setup.state()
            settings = self._setup.current() if state.ready else None
            if settings is None:
                raise NotReady(state.problems or {"settings": "not set up yet"})
            self._built = build_core(settings)
        return self._built
