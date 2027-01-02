"""Setting up: reading, checking and storing the user's settings.

It needs only the store and the run lock, so it works before the first set
up, and says "not set up yet" instead of failing. Which settings are good
enough to run is the domain's rule (``Settings.problems``); this use case
reports it, and stores.

It also knows whether what is stored changed since it last looked: every
read of the store is a look, and ``version`` grows when a look finds
something else than the one before, whoever wrote it.

A form works with the settings as text (``SettingTexts``): ``to_edit``
hands over what is stored, good or bad, ``check_texts`` says what is wrong
with texts being typed, ``look`` says whether one of the showroom and the
archive is there, and ``save_texts`` stores them.

Promises: ``check`` and ``check_texts`` change nothing and never touch the
showroom or the archive: an unreachable one is not a problem here,
because a NAS that is offline must not stop the user from configuring, and
looking can take most of a minute. Only ``look`` touches them, so a client
can ask it on the side. A bad value never hides the others.

``store`` and ``save_texts`` hold the run lock while they write, so the
settings never change under a run, of this process or another, and no run
starts on settings half written. Both refuse before writing anything:
``store`` only areas that overlap (``AreasOverlap``) and settings the app
cannot carry out (``SettingUnavailable``), anything else wrong is stored
and reported in the state it returns; ``save_texts`` refuses every problem
(``SettingsHaveProblems``). A store that exists but cannot be read is
reported as a state whose problems name each setting at fault (``state``),
never guessed.
"""

from __future__ import annotations

import contextlib
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import structlog

from photo_darkroom_manager.core.domain.command_template import (
    CommandTemplate,
    TemplateBroken,
)
from photo_darkroom_manager.core.domain.device_names import DeviceNames
from photo_darkroom_manager.core.domain.refusal import Refusal
from photo_darkroom_manager.core.domain.runs import exclusive
from photo_darkroom_manager.core.domain.settings import (
    AREAS,
    AreasOverlap,
    Settings,
    SettingTexts,
    SettingUnavailable,
    TransferKind,
    folder_from_text,
    overlapping_areas,
    require_apart_from_darkroom,
    same_folder,
    text_without_spaces,
)
from photo_darkroom_manager.core.filesystem.run_lock import RunLock
from photo_darkroom_manager.core.ports.settings_store import (
    FILE,
    SettingsStore,
    SettingsUnreadable,
)

__all__ = [
    "NOT_SET_UP",
    "AreaLook",
    "SavedSettings",
    "Setting",
    "SettingUp",
    "SettingsHaveProblems",
    "SettingsToEdit",
    "SetupState",
    "TextsChecked",
]

log = structlog.get_logger(__name__)

Setting = str
"""A setting's name: a field of ``Settings``, or ``"file"`` for the store."""

SAVING = "settings change"
"""What the run lock is held for while settings are written."""

_COMMANDS = ("cull_command", "edit_command")

_DEVICES = "devices"

_NOT_THERE_NOW = (
    "This folder is not there now. Is the drive connected, or is the name misspelled?"
)
_NOT_TEXT = (
    "The settings file does not hold this as text. Saving writes what the field shows."
)
_DEVICES_NOT_TEXT = (
    "The settings file does not hold this as text. Write the names with commas "
    "between them, like Camera, Phone."
)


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


@dataclass(frozen=True)
class TextsChecked:
    """What is wrong with texts, in words for the user.

    Args:
        problems: What stops them from being saved.
        warnings: What can be saved, but is worth a look.
    """

    problems: dict[Setting, str] = field(default_factory=dict)
    warnings: dict[Setting, str] = field(default_factory=dict)


@dataclass(frozen=True)
class AreaLook:
    """What looking at the showroom or archive typed found; both may be empty."""

    problem: str | None = None
    warning: str | None = None


@dataclass(frozen=True)
class SettingsToEdit:
    """The stored settings, to fill a form with.

    Args:
        texts: Each setting as stored, good or bad; empty when not stored.
        checked: What is wrong with those texts.
        stored: Whether there is a settings file at all.
        file: The file they are kept in.
        unreadable: Why the file cannot be read at all; saving replaces it.
    """

    texts: SettingTexts
    checked: TextsChecked
    stored: bool
    file: Path
    unreadable: str | None = None


@dataclass(frozen=True)
class SavedSettings:
    """What saving the texts came to.

    Args:
        settings: The settings now stored.
        warnings: What is still worth a look.
        kept_copy: Where the old file was copied, when it could not be read.
        darkroom_changed: The darkroom stored now is another than the one
            that was in use, or none was in use.
    """

    settings: Settings
    warnings: dict[Setting, str]
    kept_copy: Path | None = None
    darkroom_changed: bool = False


class SettingsHaveProblems(Refusal):
    """Texts with problems were given to save; nothing was stored."""

    def __init__(self, checked: TextsChecked) -> None:
        super().__init__("; ".join(f"{k}: {v}" for k, v in checked.problems.items()))
        self.checked = checked


class SettingUp:
    """Sets up the app's settings.

    Args:
        store: Keeps the settings between runs.
        run_lock: The lock every changing run holds.
        when_changed: Called when a look finds other settings than the one
            before, before ``version`` grows.
        darkroom_in_use: The darkroom the app works in now; ``None``: none.
    """

    def __init__(
        self,
        store: SettingsStore,
        run_lock: RunLock,
        *,
        when_changed: Callable[[], None] = lambda: None,
        darkroom_in_use: Callable[[], Path | None] = lambda: None,
    ) -> None:
        self._store = store
        self._run_lock = run_lock
        self._when_changed = when_changed
        self._darkroom_in_use = darkroom_in_use
        self._looking = threading.Lock()
        self._seen: object = _NOT_LOOKED
        self._version = 0

    @property
    def version(self) -> int:
        """Grows each time the stored settings are found to have changed."""
        return self._version

    def current(self) -> Settings | None:
        """The stored settings; ``None`` when not set up.

        Raises:
            SettingsUnreadable: Settings are stored but cannot be read;
                ``state`` reports that as a state instead.
        """
        with self._looking:
            try:
                settings = self._store.load()
            except SettingsUnreadable as unreadable:
                self._saw(tuple(sorted(unreadable.problems.items())))
                raise
            self._saw(None if settings is None else _as_written(settings))
            return settings

    def _saw(self, stored: object) -> None:
        if self._seen is not _NOT_LOOKED and stored != self._seen:
            self._when_changed()
            self._version += 1
        self._seen = stored

    def _look(self) -> None:
        """Notice a change of the stored settings, readable or not."""
        with contextlib.suppress(SettingsUnreadable):
            self.current()

    def state(self) -> SetupState:
        """The state of the stored settings: ``NOT_SET_UP`` before the
        first set up, the problems of an unreadable store, else ``check``."""
        try:
            settings = self.current()
        except SettingsUnreadable as unreadable:
            return SetupState(ready=False, problems=dict(unreadable.problems))
        return NOT_SET_UP if settings is None else self.check(settings)

    def check(self, settings: Settings) -> SetupState:
        """What is wrong with *settings*; nothing is stored."""
        problems = settings.problems()
        warnings: dict[Setting, str] = {}
        for name in _COMMANDS:
            template: CommandTemplate | None = getattr(settings, name)
            if template is not None and (broken := _why_broken(template)):
                warnings[name] = broken
        return SetupState(ready=not problems, problems=problems, warnings=warnings)

    def store(self, settings: Settings) -> SetupState:
        """Keep *settings* in place of the stored ones; report their state.

        Raises:
            AreasOverlap: Two areas are the same folder or one is inside
                another; nothing was stored.
            SettingUnavailable: A setting asks for what the app cannot do;
                nothing was stored.
            RunInProgress: A run is changing files; nothing was stored.
            OSError: The store cannot be written.
        """
        overlaps = settings.overlaps()
        if overlaps:
            raise AreasOverlap(overlaps)
        unavailable = settings.unavailable()
        if unavailable:
            raise SettingUnavailable(unavailable)
        with exclusive(self._run_lock, SAVING):
            self._look()
            self._store.save(settings)
            self._look()
        log.info("settings_stored")
        return self.check(settings)

    def to_edit(self) -> SettingsToEdit:
        """The stored settings as text, with what is wrong with each."""
        self._look()
        stored = self._store.read_texts()
        file = self._store.location
        if stored is None:
            texts = SettingTexts()
            return SettingsToEdit(texts, self.check_texts(texts), False, file)
        return SettingsToEdit(
            stored.texts,
            self.check_texts(stored.texts),
            True,
            file,
            stored.problems.get(FILE),
        )

    def check_texts(self, texts: SettingTexts) -> TextsChecked:
        """What is wrong with *texts* as typed; nothing is stored, and the
        showroom and archive are not looked at."""
        problems: dict[Setting, str] = {}
        warnings: dict[Setting, str] = {}
        folders: dict[Setting, Path] = {}
        for area in AREAS:
            try:
                folders[area] = folder_from_text(getattr(texts, area))
            except ValueError as error:
                problems[area] = str(error)
        for area, why in overlapping_areas(folders).items():
            problems[area] = f"This is {why}."
        darkroom = folders.get("darkroom")
        if darkroom is not None and "darkroom" not in problems:
            why_not = _why_no_darkroom(darkroom)
            if why_not:
                problems["darkroom"] = why_not
        for name in _COMMANDS:
            typed = text_without_spaces(getattr(texts, name))
            if typed and (broken := _why_broken(CommandTemplate(typed))):
                warnings[name] = broken
        if why := _why_no_transfer(texts.transfer):
            problems["transfer"] = why
        if wrong := DeviceNames(texts.devices).problem():
            problems[_DEVICES] = wrong
        self._add_what_the_file_holds_wrong(texts, problems, warnings)
        order = (*AREAS, _DEVICES, *_COMMANDS, "transfer")
        return TextsChecked(
            {name: problems[name] for name in order if name in problems},
            {name: warnings[name] for name in order if name in warnings},
        )

    def look(self, area: str, texts: SettingTexts) -> AreaLook:
        """Whether the showroom or archive typed in *texts* is there.

        This touches the folder, which for a network folder that is off can
        take most of a minute.
        """
        try:
            folder = folder_from_text(getattr(texts, area))
        except ValueError:
            return AreaLook()  # check_texts says why
        try:
            if not folder.is_dir():
                return AreaLook(warning=_NOT_THERE_NOW)
            darkroom = folder_from_text(texts.darkroom)
            # An overlap the paths show already is check_texts's to report.
            plain = overlapping_areas({"darkroom": darkroom, area: folder})
            if darkroom.is_dir() and not plain:
                require_apart_from_darkroom(area, folder, darkroom)
        except AreasOverlap as overlap:
            why = overlap.problems.get(area)
            return AreaLook(
                problem=f"This is {why}, through a link."
                if why
                else "This folder holds the darkroom, through a link."
            )
        except ValueError:
            return AreaLook()  # no darkroom typed to compare with
        except OSError as error:
            return AreaLook(warning=f"This folder cannot be read: {error.strerror}")
        return AreaLook()

    def save_texts(self, texts: SettingTexts) -> SavedSettings:
        """Store *texts*; the file is not written when nothing would change.

        Raises:
            SettingsHaveProblems: Something in them stops the app from
                running; nothing was stored.
            RunInProgress: A run is changing files; nothing was stored.
            OSError: The store cannot be written; it is as it was.
        """
        checked = self.check_texts(texts)
        if checked.problems:
            raise SettingsHaveProblems(checked)
        settings = _settings_from(texts)
        with exclusive(self._run_lock, SAVING):
            in_use = self._darkroom_in_use()
            try:
                before = self.current()
            except SettingsUnreadable:
                before = None
            kept_copy = None
            if before is None or _as_written(before) != _as_written(settings):
                kept_copy = self._store.save(settings)
                log.info("settings_stored")
                self._look()
        changed = in_use is None or not same_folder(in_use, settings.darkroom)
        # What the file held wrong is gone now.
        warnings = self.check(settings).warnings
        return SavedSettings(settings, warnings, kept_copy, changed)

    def _add_what_the_file_holds_wrong(
        self,
        texts: SettingTexts,
        problems: dict[Setting, str],
        warnings: dict[Setting, str],
    ) -> None:
        """A command or the devices written as something else than text read as
        text in a form; say so while the field still shows it."""
        stored = self._store.read_texts()
        if stored is None:
            return
        for name in (*_COMMANDS, _DEVICES):
            shown = getattr(texts, name)
            if name not in stored.problems or shown != getattr(stored.texts, name):
                continue
            if name == _DEVICES and shown.startswith(("[", "{")):
                # A list is an easy thing to write there, and its brackets
                # would be saved as part of the names.
                problems[name] = _DEVICES_NOT_TEXT
            else:
                warnings[name] = _NOT_TEXT


_NOT_LOOKED = object()


def _why_broken(template: CommandTemplate) -> str | None:
    try:
        _ = template.tokens  # raises when the template is broken
    except TemplateBroken as broken:
        return str(broken)
    return None


def _why_no_darkroom(darkroom: Path) -> str | None:
    try:
        if darkroom.is_dir():
            return None
        there = darkroom.exists()
    except (OSError, ValueError):
        there = False
    return "This is a file, not a folder." if there else "This folder does not exist."


def _why_no_transfer(text: str) -> str | None:
    try:
        kind = TransferKind(text)
    except ValueError:
        return f"This version cannot move files with {text!r}."
    if kind is TransferKind.RCLONE:
        return "This version cannot move files with rclone yet."
    return None


def _settings_from(texts: SettingTexts) -> Settings:
    """Texts without problems as settings."""
    cull = text_without_spaces(texts.cull_command)
    edit = text_without_spaces(texts.edit_command)
    devices = text_without_spaces(texts.devices)
    return Settings(
        folder_from_text(texts.darkroom),
        folder_from_text(texts.showroom),
        folder_from_text(texts.archive),
        CommandTemplate(cull) if cull else None,
        CommandTemplate(edit) if edit else None,
        TransferKind(texts.transfer),
        DeviceNames(devices) if devices else None,
    )


def _as_written(settings: Settings) -> tuple[object, ...]:
    """What the store would write: paths that differ in case are different."""
    return (
        *(str(getattr(settings, area)) for area in AREAS),
        settings.cull_command,
        settings.edit_command,
        settings.transfer,
        settings.devices,
    )
