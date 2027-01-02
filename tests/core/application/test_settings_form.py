"""Tests for the settings as a form works with them: text, good or bad."""

import dataclasses
import os
import stat
from pathlib import Path

import pytest
import yaml
from conftest import link_dir

from photo_darkroom_manager.core.adapters.yaml_settings_store import (
    YamlSettingsStore,
)
from photo_darkroom_manager.core.application.setting_up import (
    SettingsHaveProblems,
    SettingUp,
)
from photo_darkroom_manager.core.domain.device_names import DeviceNames
from photo_darkroom_manager.core.domain.runs import RunInProgress
from photo_darkroom_manager.core.domain.settings import (
    AreasOverlap,
    SettingTexts,
)
from photo_darkroom_manager.core.filesystem.run_lock import RunLock

from .conftest import Areas


@pytest.fixture
def config(tmp_path: Path) -> Path:
    return tmp_path / "config" / "config.yaml"


@pytest.fixture
def setting_up(config: Path, tmp_path: Path) -> SettingUp:
    return SettingUp(YamlSettingsStore(config.parent), RunLock(tmp_path / "data"))


@pytest.fixture
def texts(areas: Areas) -> SettingTexts:
    return SettingTexts(str(areas.darkroom), str(areas.showroom), str(areas.archive))


def write(config: Path, data: dict[str, object]) -> None:
    config.parent.mkdir(exist_ok=True)
    config.write_text(yaml.safe_dump(data), encoding="utf-8")


def stored(config: Path) -> dict[str, object]:
    return yaml.safe_load(config.read_text(encoding="utf-8"))


def test_without_a_file_every_field_is_empty(setting_up: SettingUp) -> None:
    form = setting_up.to_edit()

    assert (form.stored, form.unreadable) == (False, None)
    assert form.texts == SettingTexts()
    assert set(form.checked.problems) == {"darkroom", "showroom", "archive"}


def test_one_bad_value_hides_none_of_the_others(
    setting_up: SettingUp, config: Path, areas: Areas
) -> None:
    write(
        config,
        {
            "darkroom": str(areas.darkroom),
            "showroom": 42,
            "archive": "~/somewhere",
            "cull_command": ["a", "b"],
            "edit_command": 'edit "{folder}"',
            "transfer": "rclone",
            "unknown": 1,
        },
    )

    form = setting_up.to_edit()

    assert form.texts == SettingTexts(
        str(areas.darkroom),
        "42",
        "~/somewhere",
        "[a, b]",
        'edit "{folder}"',
        "rclone",
    )
    assert list(form.checked.problems) == ["showroom", "transfer"]
    assert "full path" in form.checked.problems["showroom"]
    assert "rclone" in form.checked.problems["transfer"]
    assert list(form.checked.warnings) == ["cull_command"]
    assert "not hold this as text" in form.checked.warnings["cull_command"]


def test_a_file_that_is_not_yaml_gives_empty_fields_and_why(
    setting_up: SettingUp, config: Path
) -> None:
    config.parent.mkdir()
    config.write_text("darkroom: [", encoding="utf-8")

    form = setting_up.to_edit()

    assert form.texts == SettingTexts()
    assert form.stored and form.unreadable is not None
    assert str(config) in form.unreadable


@pytest.mark.parametrize(
    ("darkroom", "problem"),
    [
        ("", "Enter the folder"),
        ("   ", "Enter the folder"),
        ("photos", "full path"),
        ("./photos", "full path"),
        (r"C:photos" if os.name == "nt" else "C:photos", "full path"),
        ('""', "Enter the folder"),
    ],
)
def test_a_folder_must_be_a_full_path(
    setting_up: SettingUp, texts: SettingTexts, darkroom: str, problem: str
) -> None:
    checked = setting_up.check_texts(SettingTexts(darkroom, texts.showroom, "/a/b"))

    assert problem in checked.problems["darkroom"]


def test_quotes_and_outer_spaces_are_dropped(
    setting_up: SettingUp, config: Path, areas: Areas
) -> None:
    saved = setting_up.save_texts(
        SettingTexts(
            f'  "{areas.darkroom}"  ',
            f"'{areas.showroom}'",
            f"{areas.archive}{os.sep}",
            '  "program" "{folder}"  ',
            "   ",
        )
    )

    assert saved.settings.darkroom == areas.darkroom
    assert stored(config) == {
        "darkroom": str(areas.darkroom),
        "showroom": str(areas.showroom),
        "archive": str(areas.archive),
        "cull_command": '"program" "{folder}"',
    }


def test_the_home_folder_may_be_written_as_a_tilde(
    setting_up: SettingUp, texts: SettingTexts
) -> None:
    checked = setting_up.check_texts(
        SettingTexts(texts.darkroom, "~/show", "~/archive")
    )

    assert checked.problems == {}


def test_overlaps_are_named_also_when_another_field_is_bad(
    setting_up: SettingUp, areas: Areas
) -> None:
    checked = setting_up.check_texts(
        SettingTexts(str(areas.darkroom), str(areas.darkroom / "in"), "relative")
    )

    assert checked.problems["showroom"] == "This is inside the darkroom."
    assert "full path" in checked.problems["archive"]


def test_checking_never_looks_at_the_showroom_or_archive(
    setting_up: SettingUp, areas: Areas, monkeypatch: pytest.MonkeyPatch
) -> None:
    away = [Path(str(areas.darkroom) + suffix) for suffix in ("-show", "-arch")]
    looked: list[Path] = []
    real_stat = os.stat

    def watched(path, *args, **kwargs):
        if any(str(path).startswith(str(gone)) for gone in away):
            looked.append(path)
        return real_stat(path, *args, **kwargs)

    monkeypatch.setattr(os, "stat", watched)
    monkeypatch.setattr(os, "lstat", watched)
    texts = SettingTexts(str(areas.darkroom), str(away[0]), str(away[1]))

    assert setting_up.check_texts(texts).problems == {}
    setting_up.save_texts(texts)
    assert setting_up.state().ready
    assert looked == []


def test_a_command_that_is_broken_warns_and_is_saved(
    setting_up: SettingUp, texts: SettingTexts
) -> None:
    broken = SettingTexts(texts.darkroom, texts.showroom, texts.archive, "view {nope}")

    assert "nope" in setting_up.check_texts(broken).warnings["cull_command"]
    assert "cull_command" in setting_up.save_texts(broken).warnings


def test_problems_are_refused_and_nothing_is_written(
    setting_up: SettingUp, config: Path
) -> None:
    with pytest.raises(SettingsHaveProblems) as refused:
        setting_up.save_texts(SettingTexts())

    assert set(refused.value.checked.problems) == {"darkroom", "showroom", "archive"}
    assert not config.exists()


def test_saving_what_is_stored_writes_nothing(
    setting_up: SettingUp, config: Path, texts: SettingTexts
) -> None:
    setting_up.save_texts(texts)
    content = config.read_text(encoding="utf-8") + "# by hand\n"
    config.write_text(content, encoding="utf-8")

    setting_up.save_texts(setting_up.to_edit().texts)

    assert config.read_text(encoding="utf-8") == content


def test_saving_keeps_unknown_keys_and_sets_the_transfer(
    setting_up: SettingUp, config: Path, areas: Areas, texts: SettingTexts
) -> None:
    write(
        config,
        {
            "darkroom": str(areas.darkroom),
            "transfer": "rclone",
            "log_level": "DEBUG",
        },
    )

    setting_up.save_texts(texts)

    assert stored(config)["log_level"] == "DEBUG"
    assert "transfer" not in stored(config)


def test_a_broken_file_is_kept_beside_and_no_copy_is_overwritten(
    setting_up: SettingUp, config: Path, texts: SettingTexts
) -> None:
    config.parent.mkdir()
    for number, content in enumerate(["one: [", "two: ["]):
        config.write_text(content, encoding="utf-8")
        saved = setting_up.save_texts(texts)
        assert saved.kept_copy is not None
        assert saved.kept_copy.read_text(encoding="utf-8") == content
        name = "config.broken.yaml" if number == 0 else "config.broken-2.yaml"
        assert saved.kept_copy.name == name

    assert (config.parent / "config.broken.yaml").read_text() == "one: ["


def test_a_crash_while_writing_leaves_the_old_file(
    setting_up: SettingUp,
    config: Path,
    texts: SettingTexts,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    setting_up.save_texts(texts)
    content = config.read_bytes()

    def crash(*_args: object) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(os, "replace", crash)
    with pytest.raises(KeyboardInterrupt):
        setting_up.save_texts(
            SettingTexts(texts.darkroom, texts.showroom, texts.archive, "cull")
        )

    assert config.read_bytes() == content
    assert [p.name for p in config.parent.iterdir()] == ["config.yaml"]


def test_a_read_only_file_is_left_as_it_is(
    setting_up: SettingUp, config: Path, texts: SettingTexts
) -> None:
    setting_up.save_texts(texts)
    content = config.read_bytes()
    config.chmod(stat.S_IREAD)
    try:
        with pytest.raises(PermissionError):
            setting_up.save_texts(
                SettingTexts(texts.darkroom, texts.showroom, texts.archive, "cull")
            )
    finally:
        config.chmod(stat.S_IREAD | stat.S_IWRITE)

    assert config.read_bytes() == content


def test_nothing_is_saved_while_a_run_goes_on(
    setting_up: SettingUp, config: Path, texts: SettingTexts, tmp_path: Path
) -> None:
    with (
        RunLock(tmp_path / "data").held("tidy"),
        pytest.raises(RunInProgress, match="tidy"),
    ):
        setting_up.save_texts(texts)

    assert not config.exists()


def test_looking_says_when_a_folder_is_not_there(
    setting_up: SettingUp, texts: SettingTexts, tmp_path: Path
) -> None:
    gone = SettingTexts(texts.darkroom, str(tmp_path / "gone"), texts.archive)

    assert "not there now" in (setting_up.look("showroom", gone).warning or "")
    assert setting_up.look("archive", gone).warning is None


def test_looking_finds_a_link_into_the_darkroom(
    setting_up: SettingUp, texts: SettingTexts, areas: Areas, tmp_path: Path
) -> None:
    link = tmp_path / "linked"
    link_dir(link, areas.darkroom)
    linked = SettingTexts(texts.darkroom, str(link), texts.archive)

    assert setting_up.check_texts(linked).problems == {}
    assert "through a link" in (setting_up.look("showroom", linked).problem or "")


def test_looking_leaves_a_plain_overlap_to_the_check(
    setting_up: SettingUp, texts: SettingTexts, areas: Areas
) -> None:
    holding = SettingTexts(texts.darkroom, str(areas.darkroom.parent), texts.archive)

    assert setting_up.check_texts(holding).problems
    assert setting_up.look("showroom", holding).problem is None


def test_a_darkroom_that_is_a_link_to_another_area_is_a_problem(
    setting_up: SettingUp, texts: SettingTexts, areas: Areas, tmp_path: Path
) -> None:
    link = tmp_path / "linked"
    link_dir(link, areas.showroom)
    linked = SettingTexts(str(link), texts.showroom, texts.archive)

    assert "showroom" in setting_up.check_texts(linked).problems


def test_the_guard_refuses_a_link_into_the_darkroom(
    areas: Areas, tmp_path: Path
) -> None:
    from photo_darkroom_manager.core.domain.settings import (
        require_apart_from_darkroom,
    )

    link = tmp_path / "linked"
    link_dir(link, areas.darkroom)

    with pytest.raises(AreasOverlap):
        require_apart_from_darkroom("archive", link, areas.darkroom)


def _with_devices(texts: SettingTexts, devices: str) -> SettingTexts:
    return dataclasses.replace(texts, devices=devices)


def test_the_devices_are_stored_as_one_line(
    setting_up: SettingUp, config: Path, texts: SettingTexts
) -> None:
    saved = setting_up.save_texts(_with_devices(texts, "  Camera, Phone "))

    assert saved.settings.devices == DeviceNames("Camera, Phone")
    assert stored(config)["devices"] == "Camera, Phone"
    assert setting_up.to_edit().texts.devices == "Camera, Phone"

    setting_up.save_texts(_with_devices(texts, " "))
    assert "devices" not in stored(config)


def test_a_wrong_device_is_a_problem_and_hides_no_other(
    setting_up: SettingUp, config: Path, texts: SettingTexts
) -> None:
    wrong = dataclasses.replace(
        texts, showroom="relative", devices="Camera, a:b", cull_command="view {nope}"
    )

    checked = setting_up.check_texts(wrong)

    assert list(checked.problems) == ["showroom", "devices"]
    assert checked.problems["devices"].startswith('"a:b" cannot be used')
    assert list(checked.warnings) == ["cull_command"]
    with pytest.raises(SettingsHaveProblems):
        setting_up.save_texts(_with_devices(texts, "a:b"))
    assert not config.exists()


def test_a_wrong_device_written_by_hand_stops_the_app(
    setting_up: SettingUp, config: Path, texts: SettingTexts
) -> None:
    setting_up.save_texts(texts)
    write(config, stored(config) | {"devices": "Camera, a:b"})

    state = setting_up.state()

    # Without the names, other folders would be taken for a device's.
    assert not state.ready
    assert list(state.problems) == ["devices"]
    assert setting_up.to_edit().texts.devices == "Camera, a:b"


def test_devices_written_as_a_list_are_not_saved_with_its_brackets(
    setting_up: SettingUp, config: Path, texts: SettingTexts
) -> None:
    setting_up.save_texts(texts)
    write(config, stored(config) | {"devices": ["Camera", "Phone"]})

    form = setting_up.to_edit()

    assert "with commas" in form.checked.problems["devices"]
    setting_up.save_texts(_with_devices(form.texts, "Camera, Phone"))
    assert stored(config)["devices"] == "Camera, Phone"


def test_a_device_that_reads_as_a_number_only_warns(
    setting_up: SettingUp, config: Path, texts: SettingTexts
) -> None:
    setting_up.save_texts(texts)
    write(config, stored(config) | {"devices": 360})

    form = setting_up.to_edit()

    assert (form.texts.devices, form.checked.problems) == ("360", {})
    assert list(form.checked.warnings) == ["devices"]
    assert setting_up.save_texts(form.texts).settings.devices == DeviceNames("360")
    assert setting_up.state().ready
