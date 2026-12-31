"""The settings store: where the user's settings are kept between runs.

Promises: ``load`` gives back what ``save`` stored, field by field; it
answers ``None`` when nothing was ever stored (not set up yet), and never
guesses a setting it cannot read: a store it cannot read is a
``SettingsUnreadable`` naming each setting at fault. Whether the settings
are good enough to run is not the store's question (``Settings.problems``).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

from photo_darkroom_manager.core.domain.settings import Settings

__all__ = ["FILE", "SettingsStore", "SettingsUnreadable"]

FILE = "file"
"""The key of a problem with the whole store, not one setting."""


class SettingsUnreadable(Exception):
    """Stored settings exist but cannot be read as ``Settings``.

    Args:
        problems: Why, per setting name; ``FILE`` when the whole store is
            at fault (unreadable, not the expected format).
    """

    def __init__(self, problems: Mapping[str, str]) -> None:
        super().__init__("; ".join(f"{k}: {v}" for k, v in problems.items()))
        self.problems = dict(problems)


class SettingsStore(Protocol):
    """Keeps one set of settings."""

    def load(self) -> Settings | None:
        """The stored settings; ``None`` when none were stored yet.

        Raises:
            SettingsUnreadable: Settings are stored but cannot be read.
        """
        ...

    def save(self, settings: Settings) -> None:
        """Store *settings* in place of the ones stored before.

        Raises:
            OSError: The store cannot be written.
        """
        ...
