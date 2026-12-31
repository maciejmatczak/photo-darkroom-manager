"""Setting up: reading, checking and storing the user's settings.

It lives outside the core it helps build: it needs only the store, so it
works before the first set up, and says "not set up yet" instead of
failing. Which settings are good enough to run is the domain's rule
(``Settings.problems``); this use case reports it, and stores.

Promises: ``check`` changes nothing and never touches the showroom or the
archive: an unreachable one is not a problem here (9h), because a NAS that
is offline must not stop the user from configuring. ``store`` refuses only
areas that overlap (``AreasOverlap``) and settings the app cannot carry out
(``SettingUnavailable``), before writing anything; anything else wrong is
stored and reported in the state it returns. A store that
exists but cannot be read is reported as a state whose problems name each
setting at fault (``state``), never guessed.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import structlog

from photo_darkroom_manager.core.domain.command_template import (
    CommandTemplate,
    TemplateBroken,
)
from photo_darkroom_manager.core.domain.settings import (
    AreasOverlap,
    Settings,
    SettingUnavailable,
)
from photo_darkroom_manager.core.ports.settings_store import (
    SettingsStore,
    SettingsUnreadable,
)

__all__ = ["NOT_SET_UP", "Setting", "SettingUp", "SetupState"]

log = structlog.get_logger(__name__)

Setting = str
"""A setting's name: a field of ``Settings``, or ``"file"`` for the store."""

_COMMANDS = ("cull_command", "edit_command")


@dataclass(frozen=True)
class SetupState:
    """Whether the core can be built, and what the user should fix.

    Args:
        ready: True when no required setting has a problem.
        problems: Required settings: why the core cannot run.
        warnings: Optional settings: the app runs, without that feature.
    """

    ready: bool
    problems: dict[Setting, str] = field(default_factory=dict)
    warnings: dict[Setting, str] = field(default_factory=dict)


NOT_SET_UP = SetupState(ready=False)
"""The state before any settings were stored: not a problem, a first run."""


class SettingUp:
    """Sets up the app's settings.

    Args:
        store: Keeps the settings between runs.
    """

    def __init__(self, store: SettingsStore) -> None:
        self.settings_store = store

    def current(self) -> Settings | None:
        """The stored settings, to fill a form; ``None`` when not set up.

        Raises:
            SettingsUnreadable: Settings are stored but cannot be read;
                ``state`` reports that as a state instead.
        """
        return self.settings_store.load()

    def state(self) -> SetupState:
        """The state of the stored settings: ``NOT_SET_UP`` before the
        first set up, the problems of an unreadable store, else ``check``."""
        try:
            settings = self.settings_store.load()
        except SettingsUnreadable as unreadable:
            return SetupState(ready=False, problems=dict(unreadable.problems))
        return NOT_SET_UP if settings is None else self.check(settings)

    def check(self, settings: Settings) -> SetupState:
        """What is wrong with *settings*; nothing is stored."""
        problems = settings.problems()
        warnings: dict[Setting, str] = {}
        for name in _COMMANDS:
            template: CommandTemplate | None = getattr(settings, name)
            if template is None:
                continue
            try:
                _ = template.tokens  # raises when the template is broken
            except TemplateBroken as broken:
                warnings[name] = str(broken)
        return SetupState(ready=not problems, problems=problems, warnings=warnings)

    def store(self, settings: Settings) -> SetupState:
        """Keep *settings* in place of the stored ones; report their state.

        Raises:
            AreasOverlap: Two areas are the same folder or one is inside
                another; nothing was stored.
            SettingUnavailable: A setting asks for what the app cannot do;
                nothing was stored.
            OSError: The store cannot be written.
        """
        overlaps = settings.overlaps()
        if overlaps:
            raise AreasOverlap(overlaps)
        unavailable = settings.unavailable()
        if unavailable:
            raise SettingUnavailable(unavailable)
        self.settings_store.save(settings)
        log.info("settings_stored")
        return self.check(settings)
