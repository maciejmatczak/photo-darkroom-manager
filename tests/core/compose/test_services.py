"""Tests for the services of the settings that hold now: when they are kept,
when they are built again, and when there are none."""

from dataclasses import replace
from pathlib import Path

import pytest
from conftest import Roots

from photo_darkroom_manager.core.adapters.yaml_settings_store import (
    YamlSettingsStore,
)
from photo_darkroom_manager.core.application.setting_up import SettingUp
from photo_darkroom_manager.core.compose.services import CurrentServices
from photo_darkroom_manager.core.domain.settings import NotReady, Settings
from photo_darkroom_manager.core.filesystem.run_lock import RunLock


@pytest.fixture
def store(tmp_path: Path) -> YamlSettingsStore:
    return YamlSettingsStore(tmp_path / "config")


@pytest.fixture
def setup(store: YamlSettingsStore, tmp_path: Path) -> SettingUp:
    return SettingUp(store, RunLock(tmp_path / "data"))


@pytest.fixture
def current(
    setup: SettingUp, store: YamlSettingsStore, tmp_path: Path
) -> CurrentServices:
    return CurrentServices(setup, store, tmp_path / "runs")


@pytest.fixture
def settings(roots: Roots) -> Settings:
    return Settings(roots.darkroom, roots.showroom, roots.archive)


def test_there_are_none_before_the_set_up(current: CurrentServices) -> None:
    with pytest.raises(NotReady, match="not set up yet"):
        current.services()
    assert current.darkroom_in_use is None


def test_they_are_kept_while_the_settings_are_the_same(
    current: CurrentServices, store: YamlSettingsStore, settings: Settings
) -> None:
    store.save(settings)
    services = current.services()

    store.save(settings)

    assert current.services() is services
    assert current.darkroom_in_use == settings.darkroom


def test_other_settings_build_them_again(
    current: CurrentServices,
    store: YamlSettingsStore,
    settings: Settings,
    tmp_path: Path,
) -> None:
    store.save(settings)
    services = current.services()
    other = tmp_path / "other"
    other.mkdir()

    store.save(replace(settings, darkroom=other))

    assert current.services() is not services
    assert current.darkroom_in_use == other


@pytest.mark.parametrize("broken", ["unreadable", "with problems", "removed"])
def test_settings_that_broke_leave_none(
    current: CurrentServices,
    store: YamlSettingsStore,
    settings: Settings,
    tmp_path: Path,
    broken: str,
) -> None:
    store.save(settings)
    current.services()
    if broken == "unreadable":
        store.file.write_text("darkroom: [")
    elif broken == "with problems":
        store.save(replace(settings, darkroom=tmp_path / "gone"))
    else:
        store.file.unlink()

    with pytest.raises(NotReady):
        current.services()

    assert current.darkroom_in_use is None


def test_the_same_settings_are_not_checked_again(
    current: CurrentServices, store: YamlSettingsStore, settings: Settings
) -> None:
    store.save(settings)
    services = current.services()

    settings.darkroom.rmdir()

    assert current.services() is services  # the use cases say what is gone


def test_settings_saved_while_services_are_built_are_used_next(
    current: CurrentServices,
    store: YamlSettingsStore,
    settings: Settings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store.save(settings)
    other = tmp_path / "other"
    other.mkdir()
    problems = Settings.problems

    def saved_meanwhile(checked: Settings) -> dict[str, str]:
        if checked.darkroom != other:
            store.save(replace(settings, darkroom=other))
        return problems(checked)

    monkeypatch.setattr(Settings, "problems", saved_meanwhile)
    current.services()

    current.services()

    assert current.darkroom_in_use == other
