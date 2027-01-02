"""Tests for setting up: the state of the settings, and storing them."""

from dataclasses import replace
from pathlib import Path

import pytest

from photo_darkroom_manager.core.application.setting_up import (
    NOT_SET_UP,
    SettingUp,
)
from photo_darkroom_manager.core.domain.command_template import CommandTemplate
from photo_darkroom_manager.core.domain.settings import (
    AreasOverlap,
    Settings,
    SettingUnavailable,
    TransferKind,
)
from photo_darkroom_manager.core.filesystem.run_lock import RunLock
from photo_darkroom_manager.core.ports.settings_store import (
    FILE,
    SettingsUnreadable,
)

from .conftest import Areas, FakeStore


@pytest.fixture
def settings(areas: Areas) -> Settings:
    return Settings(areas.darkroom, areas.showroom, areas.archive)


@pytest.fixture
def store() -> FakeStore:
    return FakeStore()


@pytest.fixture
def setting_up(store: FakeStore, tmp_path: Path) -> SettingUp:
    return SettingUp(store, RunLock(tmp_path / "data"))


def test_before_the_first_set_up_nothing_is_stored(setting_up: SettingUp) -> None:
    assert setting_up.current() is None
    assert setting_up.state() == NOT_SET_UP
    assert not NOT_SET_UP.ready
    assert NOT_SET_UP.problems == {}


def test_good_settings_are_ready(setting_up: SettingUp, settings: Settings) -> None:
    state = setting_up.check(settings)
    assert (state.ready, state.problems, state.warnings) == (True, {}, {})


def test_a_missing_darkroom_is_a_problem(
    setting_up: SettingUp, settings: Settings, tmp_path: Path
) -> None:
    gone = Settings(tmp_path / "gone", settings.showroom, settings.archive)
    state = setting_up.check(gone)
    assert not state.ready
    assert list(state.problems) == ["darkroom"]


def test_an_unreachable_showroom_or_archive_is_not_a_problem(
    setting_up: SettingUp, settings: Settings, tmp_path: Path
) -> None:
    offline = Settings(settings.darkroom, tmp_path / "nas1", tmp_path / "nas2")
    state = setting_up.check(offline)
    assert state.ready
    assert state.problems == {}


def test_a_broken_command_is_a_warning_not_a_problem(
    setting_up: SettingUp, settings: Settings
) -> None:
    broken = Settings(
        settings.darkroom,
        settings.showroom,
        settings.archive,
        cull_command=CommandTemplate("view {nope}"),
        edit_command=CommandTemplate('edit "{folder}"'),
    )
    state = setting_up.check(broken)
    assert state.ready
    assert list(state.warnings) == ["cull_command"]
    assert "nope" in state.warnings["cull_command"]


def test_storing_keeps_the_settings_and_reports_their_state(
    setting_up: SettingUp, store: FakeStore, settings: Settings
) -> None:
    state = setting_up.store(settings)
    assert state.ready
    assert store.saved == [settings]
    assert setting_up.current() == settings
    assert setting_up.state().ready


def test_overlapping_areas_are_refused_and_not_stored(
    setting_up: SettingUp, store: FakeStore, settings: Settings
) -> None:
    inside = Settings(settings.darkroom, settings.darkroom / "show", settings.archive)
    with pytest.raises(AreasOverlap) as raised:
        setting_up.store(inside)
    assert list(raised.value.problems) == ["showroom"]
    assert store.saved == []


def test_a_missing_folder_is_stored_and_reported_not_ready(
    setting_up: SettingUp, store: FakeStore, settings: Settings, tmp_path: Path
) -> None:
    gone = Settings(tmp_path / "gone", settings.showroom, settings.archive)
    state = setting_up.store(gone)
    assert not state.ready
    assert store.saved == [gone]


def test_an_unreadable_store_is_reported_per_setting(
    setting_up: SettingUp, store: FakeStore
) -> None:
    store.unreadable = SettingsUnreadable({"darkroom": "missing", FILE: "bad"})
    state = setting_up.state()
    assert not state.ready
    assert state.problems == {"darkroom": "missing", FILE: "bad"}
    with pytest.raises(SettingsUnreadable):
        setting_up.current()


def test_an_unavailable_transfer_is_not_stored(
    setting_up: SettingUp, store: FakeStore, settings: Settings
) -> None:
    with pytest.raises(SettingUnavailable, match="set transfer to builtin"):
        setting_up.store(replace(settings, transfer=TransferKind.RCLONE))
    assert store.saved == []


def test_the_version_grows_when_a_look_finds_other_settings(
    store: FakeStore, settings: Settings, tmp_path: Path
) -> None:
    told: list[int] = []
    setting_up = SettingUp(
        store,
        RunLock(tmp_path / "data"),
        when_changed=lambda: told.append(setting_up.version),
    )
    other = replace(settings, transfer=TransferKind.RCLONE)

    assert setting_up.current() is None
    assert (setting_up.version, told) == (0, [])  # the first look
    store.save(settings)  # as another program does
    assert setting_up.version == 0
    assert setting_up.state().ready
    assert (setting_up.version, told) == (1, [0])  # told before it grows
    setting_up.current()
    assert setting_up.version == 1
    store.save(other)
    setting_up.current()
    assert setting_up.version == 2


def test_the_version_grows_when_the_store_becomes_unreadable_and_back(
    setting_up: SettingUp, store: FakeStore, settings: Settings
) -> None:
    store.save(settings)
    setting_up.current()
    store.unreadable = SettingsUnreadable({FILE: "bad"})
    for _ in range(2):
        with pytest.raises(SettingsUnreadable):
            setting_up.current()
    assert setting_up.version == 1

    store.unreadable = None
    setting_up.current()

    assert setting_up.version == 2


def test_storing_counts_as_a_change_at_once(
    setting_up: SettingUp, store: FakeStore, settings: Settings
) -> None:
    setting_up.store(settings)

    assert setting_up.version == 1
