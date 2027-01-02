"""The settings store: where the user's settings are kept between runs.

Promises: ``load`` gives back what ``save`` stored, field by field; it
answers ``None`` when nothing was ever stored (not set up yet), and never
guesses a setting it cannot read: a store it cannot read is a
``SettingsUnreadable`` naming each setting at fault. Whether the settings
are good enough to run is not the store's question (``Settings.problems``).

``read_texts`` is for a form: it gives each setting as the store holds it,
good or bad, so one bad value hides none of the others. ``save`` never
leaves half a store behind, and keeps a copy of a store it could not read
before replacing it.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.domain.settings import Settings, SettingTexts

__all__ = ["FILE", "SettingsStore", "SettingsUnreadable", "StoredTexts"]

FILE = "file"
"""The key of a problem with the whole store, not one setting."""


class SettingsUnreadable(Refusal):
    """Stored settings exist but cannot be read as ``Settings``.

    Args:
        problems: Why, per setting name; ``FILE`` when the whole store is
            at fault (unreadable, not the expected format).
    """

    def __init__(self, problems: Mapping[str, str]) -> None:
        super().__init__("; ".join(f"{k}: {v}" for k, v in problems.items()))
        self.problems = dict(problems)


@dataclass(frozen=True)
class StoredTexts:
    """What the store holds, setting by setting.

    Args:
        texts: Each setting as text, also a bad one; empty when not there.
        problems: What ``load`` would say is wrong, per setting or ``FILE``.
            With ``FILE``, the texts are all empty.
    """

    texts: SettingTexts = SettingTexts()
    problems: dict[str, str] = field(default_factory=dict)


class SettingsStore(Protocol):
    """Keeps one set of settings."""

    @property
    def location(self) -> Path:
        """The file the settings are kept in, to tell the user."""
        ...

    def read_texts(self) -> StoredTexts | None:
        """The stored settings as text; ``None`` when none were stored yet."""
        ...

    def load(self) -> Settings | None:
        """The stored settings; ``None`` when none were stored yet.

        Raises:
            SettingsUnreadable: Settings are stored but cannot be read.
        """
        ...

    def save(self, settings: Settings) -> Path | None:
        """Store *settings* in place of the ones stored before.

        Returns:
            Where the old store was copied, when it could not be read.

        Raises:
            OSError: The store cannot be written; it is as it was.
        """
        ...
