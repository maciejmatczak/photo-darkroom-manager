"""Tests for YamlSettingsStore: the settings in today's ``config.yaml``."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml
from conftest import Roots, write_config

from photo_darkroom_manager.core.adapters.yaml_settings_store import (
    FILE_NAME,
    YamlSettingsStore,
)
from photo_darkroom_manager.core.domain.command_template import CommandTemplate
from photo_darkroom_manager.core.domain.device_names import DeviceNames
from photo_darkroom_manager.core.domain.settings import Settings, TransferKind
from photo_darkroom_manager.core.ports.settings_store import FILE, SettingsUnreadable


def _settings(roots: Roots, **values: Any) -> Settings:
    return Settings(roots.darkroom, roots.showroom, roots.archive, **values)


def _data(store: YamlSettingsStore) -> dict[str, object]:
    return yaml.safe_load(store.file.read_text(encoding="utf-8"))


def test_nothing_stored_yet_is_not_set_up(tmp_path: Path) -> None:
    assert YamlSettingsStore(tmp_path / "config").load() is None


def test_the_file_is_config_yaml_in_the_folder(tmp_path: Path) -> None:
    assert (
        YamlSettingsStore(tmp_path).file
        == tmp_path / FILE_NAME
        == tmp_path / "config.yaml"
    )


def test_todays_file_is_read(tmp_path: Path, roots: Roots) -> None:
    write_config(
        tmp_path / FILE_NAME, roots, cull_command='frv "{folder}"', log_level="DEBUG"
    )
    assert YamlSettingsStore(tmp_path).load() == _settings(
        roots, cull_command=CommandTemplate('frv "{folder}"')
    )


def test_a_round_trip_gives_back_every_setting(tmp_path: Path, roots: Roots) -> None:
    store = YamlSettingsStore(tmp_path / "config")
    settings = _settings(
        roots,
        cull_command=CommandTemplate("cull {folder}"),
        edit_command=CommandTemplate("edit {first_image_in_folder}"),
        transfer=TransferKind.RCLONE,
        devices=DeviceNames("Camera, Phone"),
    )
    store.save(settings)
    assert store.load() == settings
    assert _data(store)["transfer"] == "rclone"


def test_save_keeps_keys_it_does_not_own_and_leaves_out_defaults(
    tmp_path: Path, roots: Roots
) -> None:
    store = YamlSettingsStore(tmp_path)
    write_config(store.file, roots, log_level="DEBUG", edit_command="old {folder}")
    store.save(_settings(roots))
    assert _data(store) == {
        "darkroom": str(roots.darkroom),
        "showroom": str(roots.showroom),
        "archive": str(roots.archive),
        "log_level": "DEBUG",
    }


def test_a_saved_file_is_plain_yaml_with_the_commands_as_text(
    tmp_path: Path, roots: Roots
) -> None:
    store = YamlSettingsStore(tmp_path)
    store.save(_settings(roots, cull_command=CommandTemplate("cull {folder}")))
    assert _data(store) == {
        "darkroom": str(roots.darkroom),
        "showroom": str(roots.showroom),
        "archive": str(roots.archive),
        "cull_command": "cull {folder}",
    }


def test_a_folder_is_read_as_a_full_path(tmp_path: Path) -> None:
    store = YamlSettingsStore(tmp_path)
    store.file.write_text(
        "darkroom: ~/darkroom\nshowroom: show\narchive: /archive\n", encoding="utf-8"
    )
    settings = store.load()
    assert settings is not None
    assert settings.darkroom == (Path.home() / "darkroom").resolve()
    assert settings.showroom.is_absolute()


def test_unknown_keys_and_empty_commands_are_ignored(
    tmp_path: Path, roots: Roots
) -> None:
    write_config(tmp_path / FILE_NAME, roots, colour="blue", cull_command=None)
    assert YamlSettingsStore(tmp_path).load() == _settings(roots)


def test_every_setting_at_fault_is_named(tmp_path: Path, roots: Roots) -> None:
    path = write_config(
        tmp_path / FILE_NAME, roots, edit_command=["not", "text"], transfer="ftp"
    )
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    del data["archive"]
    path.write_text(yaml.safe_dump(data), encoding="utf-8")

    with pytest.raises(SettingsUnreadable) as unreadable:
        YamlSettingsStore(tmp_path).load()
    assert unreadable.value.problems == {
        "archive": "missing",
        "edit_command": "must be text",
        "transfer": "must be one of: builtin, rclone",
    }


@pytest.mark.parametrize(
    ("content", "problem"),
    [("{ not: valid: yaml: ", "cannot read"), ("- a list\n", "mapping")],
)
def test_a_file_that_is_not_a_mapping_is_unreadable(
    tmp_path: Path, content: str, problem: str
) -> None:
    (tmp_path / FILE_NAME).write_text(content, encoding="utf-8")
    with pytest.raises(SettingsUnreadable) as unreadable:
        YamlSettingsStore(tmp_path).load()
    assert problem in unreadable.value.problems[FILE]


def test_a_file_that_cannot_be_read_is_unreadable(tmp_path: Path) -> None:
    (tmp_path / FILE_NAME).mkdir()  # a folder where the file should be
    with pytest.raises(SettingsUnreadable) as unreadable:
        YamlSettingsStore(tmp_path).load()
    assert "cannot read" in unreadable.value.problems[FILE]


def test_saving_over_a_broken_file_replaces_it(tmp_path: Path, roots: Roots) -> None:
    store = YamlSettingsStore(tmp_path)
    store.file.write_text("- a list\n", encoding="utf-8")
    store.save(_settings(roots))
    assert store.load() == _settings(roots)
