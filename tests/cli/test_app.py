"""Contract: app/command-line commands, output, errors and exit codes."""

import errno
import io
import json
import os
import signal
import stat
import sys
import threading
import tomllib
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml
from conftest import write_config

from cli.conftest import CAMERA, Cli, Run
from photo_darkroom_manager.cli import main, run
from photo_darkroom_manager.core import Jobs
from photo_darkroom_manager.core.adapters import builtin_transfer, os_external_apps
from photo_darkroom_manager.core.application.starting_batch import StartingBatch
from photo_darkroom_manager.core.domain import publish_recipe
from photo_darkroom_manager.core.filesystem.run_lock import RunLock

COMMANDS = (
    "status",
    "config",
    "inspect",
    "open",
    "tidy",
    "cull",
    "edit",
    "rename",
    "publish",
    "archive",
    "new-batch",
)
PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"


def _ok(out: Run) -> dict:
    assert out.code == 0, out
    return out.json()


def _confirm_argv(preview: Run) -> list[str]:
    """The printed ``--confirm`` command, as argv without the program name."""
    argv = _ok(preview)["result"]["confirm"]
    assert argv[0] == "darkroom"
    return argv[1:]


def _stored(cli: Cli) -> dict:
    return yaml.safe_load(cli.settings_file.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Commands, short name
# ---------------------------------------------------------------------------


def test_help_lists_the_commands(cli: Cli) -> None:
    out = cli("--help")
    assert out.code == 0
    assert out.out.startswith("usage: darkroom")
    for command in COMMANDS:
        assert f"    {command} " in out.out


@pytest.mark.parametrize("command", COMMANDS)
def test_every_command_describes_itself(cli: Cli, command: str) -> None:
    out = cli(command, "--help")
    assert out.code == 0
    assert f"usage: darkroom {command}" in out.out.replace("\n", " ")


def test_alias_runs_the_same_command(
    cli: Cli, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    scripts = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]["scripts"]
    assert scripts["darkroom"] == scripts["dr"] == "photo_darkroom_manager.cli:main"

    camera = cli.folder("a.jpg")
    monkeypatch.chdir(camera)
    outputs = []
    for prog in ("darkroom", "dr"):
        monkeypatch.setattr(sys, "argv", [prog])
        assert main(["--config", str(cli.config), "inspect", "."]) == 0
        outputs.append(capsys.readouterr().out)
    assert outputs[0] == outputs[1]
    assert outputs[0].startswith(CAMERA)

    monkeypatch.setattr(sys, "argv", ["dr"])
    assert main(["--help"]) == 0
    assert capsys.readouterr().out.startswith("usage: darkroom")


# ---------------------------------------------------------------------------
# status and config
# ---------------------------------------------------------------------------


def test_status_when_not_set_up(cli: Cli, tmp_path: Path) -> None:
    nowhere = tmp_path / "nowhere"
    out = io.StringIO()
    code = run(
        ["--json", "--config", str(nowhere), "status"],
        cwd=cli.home,
        stdout=out,
        stderr=io.StringIO(),
        logs_dir=cli.logs,
        data_dir=cli.data,
    )
    assert code == 0
    result = json.loads(out.getvalue())["result"]
    assert result["status"] == "unconfigured"
    assert [i["key"] for i in result["issues"]] == ["darkroom", "showroom", "archive"]
    assert not nowhere.exists()


def test_status_ready(cli: Cli) -> None:
    out = cli("status")
    assert out.code == 0
    assert "status: ready" in out.out
    assert f"darkroom: {cli.roots.darkroom}" in out.out


def test_status_names_the_setting_at_fault(cli: Cli) -> None:
    cli.roots.darkroom.rmdir()
    result = _ok(cli("--json", "status"))["result"]
    assert result["status"] == "invalid"
    assert [i["key"] for i in result["issues"]] == ["darkroom"]


def test_set_the_archive_root(cli: Cli, tmp_path: Path) -> None:
    new_archive = tmp_path / "New Archive"
    new_archive.mkdir()
    out = cli("config", "set", "archive", str(new_archive))
    assert out.code == 0
    assert Path(_stored(cli)["archive"]) == new_archive.resolve()


def test_set_a_root_relative_to_the_current_folder(cli: Cli) -> None:
    (cli.home / "Archive").mkdir()
    assert cli("config", "set", "archive", "Archive").code == 0
    assert Path(_stored(cli)["archive"]) == (cli.home / "Archive").resolve()


def test_set_the_three_areas_together_the_first_time(cli: Cli, tmp_path: Path) -> None:
    fresh = tmp_path / "fresh"
    folders = [cli.home / name for name in ("d", "s", "a")]
    for folder in folders:
        folder.mkdir()
    args = ["--config", str(fresh), "config", "set"]
    for key, folder in zip(("darkroom", "showroom", "archive"), folders, strict=True):
        args += [key, str(folder)]
    assert run(args, cwd=cli.home, stdout=io.StringIO(), stderr=io.StringIO()) == 0
    stored = yaml.safe_load((fresh / "config.yaml").read_text(encoding="utf-8"))
    assert Path(stored["darkroom"]) == folders[0].resolve()


def test_the_first_set_up_needs_all_three_areas(cli: Cli, tmp_path: Path) -> None:
    fresh = tmp_path / "fresh"
    err = io.StringIO()
    code = run(
        ["--config", str(fresh), "config", "set", "darkroom", str(cli.home)],
        cwd=cli.home,
        stdout=io.StringIO(),
        stderr=err,
    )
    assert code == 3
    assert "showroom" in err.getvalue()
    assert not fresh.exists()


def test_a_value_that_is_not_a_choice(cli: Cli) -> None:
    before = cli.settings_file.read_text(encoding="utf-8")
    out = cli("--json", "config", "set", "transfer", "carrier-pigeon")
    assert out.code == 3
    error = out.json()["error"]
    assert error["kind"] == "invalid_value"
    assert "transfer" in error["message"]
    assert cli.settings_file.read_text(encoding="utf-8") == before


def test_overlapping_areas_are_refused(cli: Cli) -> None:
    out = cli("--json", "config", "set", "archive", str(cli.roots.darkroom))
    assert out.code == 3
    assert out.json()["error"]["kind"] == "refused"


def test_config_list_and_get(cli: Cli) -> None:
    listed = _ok(cli("--json", "config", "list"))["result"]
    assert list(listed["values"]) == [
        "darkroom",
        "showroom",
        "archive",
        "devices",
        "cull_command",
        "edit_command",
        "transfer",
    ]
    got = _ok(cli("--json", "config", "get", "transfer"))["result"]
    assert got == {"key": "transfer", "value": "builtin"}
    unknown = cli("config", "get", "colour")
    assert unknown.code == 3
    assert "colour" in unknown.err


def test_set_the_devices(cli: Cli) -> None:
    assert cli("config", "get", "devices").out.strip() == ""
    out = cli("config", "set", "devices", " Camera, Phone ")
    assert (out.code, out.out.strip()) == (0, "devices: Camera, Phone")
    wrong = cli("--json", "config", "set", "devices", "Camera, a:b")
    assert wrong.code == 3
    assert wrong.json()["error"]["kind"] == "invalid_value"
    assert cli("config", "get", "devices").out.strip() == "Camera, Phone"
    assert cli("config", "set", "devices", "").code == 0
    assert _ok(cli("--json", "config", "get", "devices"))["result"]["value"] is None


def test_the_log_level_is_a_flag_not_a_setting(cli: Cli) -> None:
    assert cli("config", "get", "log_level").code == 3
    assert cli("--log-level", "debug", "status").code == 0
    assert cli("--log-level", "LOUD", "status").code == 2


# ---------------------------------------------------------------------------
# inspect
# ---------------------------------------------------------------------------


def test_batch_with_depth_one(cli: Cli) -> None:
    camera = cli.folder("a.jpg", "PHOTOS/b.jpg", "PHOTOS/deep/c.jpg")
    result = _ok(cli("--json", "inspect", "--depth", "1", cwd=camera))["result"]
    assert result["id"] == CAMERA
    assert result["total"]["photos"] == 3
    assert (result["untidy_here"], result["untidy_total"]) == (1, 2)
    (photos,) = result["children"]
    assert photos["name"] == "PHOTOS"
    assert photos["child_count"] == 1
    assert "children" not in photos

    text = cli("inspect", "--depth", "1", cwd=camera).out
    assert (
        "  untidy: 1 photo or video to tidy directly here, 2 with those below" in text
    )
    assert (
        "0 videos, 0 other (2 files)  needs attention: 1 photo or video below" in text
    )
    assert "PHOTOS  [bucket]  2 photos" in text
    assert "deep" not in text
    assert "… 1 more below" in text


def test_machine_readable_inspect(cli: Cli) -> None:
    cli.folder("a.jpg")
    out = cli("--json", "inspect", "id:2026")
    assert out.code == 0
    document = json.loads(out.out)
    assert document["format"] == 1
    assert document["command"] == "inspect"
    assert document["ok"] is True
    node = document["result"]
    assert node["id"] == "2026"
    assert [c["id"] for c in node["children"]] == ["2026/2026-10 Walk"]


def test_inspect_without_a_target_outside_the_darkroom(cli: Cli) -> None:
    cli.folder()
    result = _ok(cli("--json", "inspect"))["result"]
    assert result["id"] == ""
    assert result["kind"] == "darkroom"


def test_actions_follow_the_settings(cli: Cli) -> None:
    cli.folder()
    before = _ok(cli("--json", "inspect", f"id:{CAMERA}"))["result"]["actions"]
    assert "cull" not in before
    assert cli("config", "set", "cull_command", "viewer {folder}").code == 0
    after = _ok(cli("--json", "inspect", f"id:{CAMERA}"))["result"]["actions"]
    assert "cull" in after


# ---------------------------------------------------------------------------
# preview, yes, confirm
# ---------------------------------------------------------------------------


def test_archive_preview(cli: Cli) -> None:
    camera = cli.folder("a.jpg", "b.jpg")
    out = cli("archive", ".", cwd=camera)
    assert out.code == 0
    assert f"Archive {CAMERA}: 2 files" in out.out
    fingerprint = next(
        line.split()[1] for line in out.out.splitlines() if line.startswith("plan ")
    )
    assert f"--confirm {fingerprint}" in out.out
    assert f'archive "id:{CAMERA}"' in out.out or f"archive id:{CAMERA}" in out.out
    assert (camera / "a.jpg").is_file()
    assert not any(cli.roots.archive.rglob("*.jpg"))


def test_confirm_the_plan_shown(cli: Cli) -> None:
    """Two processes: the first previews, the second runs what was agreed."""
    camera = cli.folder("a.jpg", "b.jpg")
    argv = _confirm_argv(cli("--json", "archive", ".", cwd=camera))
    out = cli(*argv)
    assert out.code == 0, out
    archived = cli.roots.archive / "2026/2026-10 Walk/Camera"
    assert (archived / "a.jpg").is_file()
    assert (archived / "b.jpg").is_file()
    assert out.json()["result"]["outcome"] == "ok"


def test_confirm_a_stale_plan(cli: Cli) -> None:
    camera = cli.folder("a.jpg")
    preview = _ok(cli("--json", "archive", f"id:{CAMERA}"))["result"]
    (camera / "late.jpg").write_bytes(b"")
    out = cli("--json", "archive", f"id:{CAMERA}", "--confirm", preview["fingerprint"])
    assert out.code == 3
    document = out.json()
    assert document["ok"] is False
    assert document["error"]["kind"] == "refused"
    message = document["error"]["message"]
    current = document["result"]["fingerprint"]
    assert preview["fingerprint"] in message
    assert current in message
    assert current != preview["fingerprint"]
    assert (camera / "a.jpg").is_file()


def test_a_made_up_fingerprint_is_refused(cli: Cli) -> None:
    camera = cli.folder("a.jpg")
    out = cli("archive", ".", "--confirm", "0123456789ab", cwd=camera)
    assert out.code == 3
    assert (camera / "a.jpg").is_file()


def test_both_options(cli: Cli) -> None:
    cli.folder("a.jpg")
    out = cli("archive", f"id:{CAMERA}", "--yes", "--confirm", "abc")
    assert out.code == 2
    assert "not allowed with argument" in out.err


def test_apply_is_the_same_yes(cli: Cli) -> None:
    camera = cli.folder("a.jpg")
    assert cli("archive", ".", "--apply", cwd=camera).code == 0
    assert not camera.exists()


def test_open_runs_at_once(cli: Cli, monkeypatch: pytest.MonkeyPatch) -> None:
    camera = cli.folder()
    opened: list[Path] = []
    monkeypatch.setattr(
        os_external_apps.OsExternalApps,
        "show_folder",
        lambda _self, path: opened.append(path),
    )
    out = cli("open", ".", cwd=camera)
    assert out.code == 0, out
    assert opened == [camera]
    assert out.out.startswith("ok: opened")


def test_apply_a_new_batch(cli: Cli) -> None:
    argv = ("--json", "new-batch", "Drone", "--date", "2027-01", "--title", "Fly")
    assert _ok(cli(*argv))["result"]["kind"] == "plan"
    assert list(cli.roots.darkroom.iterdir()) == []
    result = _ok(cli(*argv, "--yes"))["result"]
    assert result["outcome"] == "ok"
    assert result["path"] == "2027/2027-01 Fly"
    assert result["added"] == ["Drone"]
    assert (cli.roots.darkroom / "2027/2027-01 Fly/Drone/PUBLISH").is_dir()


def test_a_new_batch_takes_several_devices(cli: Cli) -> None:
    cli.folder()
    cli.folder(node_id="2026/2026-10 Walk/Phone")
    out = cli("new-batch", "camera", "phone", "--date", "2027-01")
    assert out.code == 0, out
    assert "Created batch 2027/2027-01: Camera, Phone" in out.out
    for device in ("Camera", "Phone"):
        assert (cli.roots.darkroom / "2027/2027-01" / device / "PUBLISH").is_dir()


def test_a_device_is_added_to_a_batch_after_a_question(cli: Cli) -> None:
    cli.folder("a.jpg")
    argv = ("new-batch", "Camera", "Phone", "--date", "2026-10", "--title", "Walk")
    preview = cli(*argv)
    assert "Add to batch 2026/2026-10 Walk" in preview.out
    assert not (cli.roots.darkroom / "2026/2026-10 Walk/Phone").exists()
    out = cli(*argv, "--yes")
    assert "Added to batch 2026/2026-10 Walk: Phone" in out.out
    assert (cli.roots.darkroom / "2026/2026-10 Walk/Phone/PUBLISH").is_dir()
    assert (cli.roots.darkroom / CAMERA / "a.jpg").read_bytes() == b"a.jpg"


def test_a_known_device_needs_no_question(cli: Cli) -> None:
    cli.folder()
    out = cli("--json", "new-batch", "Camera", "--date", "2027-01")
    result = _ok(out)["result"]
    assert result["outcome"] == "ok"
    assert (cli.roots.darkroom / "2027/2027-01/Camera").is_dir()


def test_apply_tidy(cli: Cli) -> None:
    camera = cli.folder("a.jpg", "b.mp4")
    out = cli("tidy", ".", "--yes", cwd=camera)
    assert out.code == 0, out
    assert "1 photo, 1 video moved (2 files)" in out.out
    assert (camera / "PHOTOS/a.jpg").is_file()
    assert (camera / "VIDEOS/b.mp4").is_file()


def test_apply_rename(cli: Cli) -> None:
    cli.folder()
    preview = cli("rename", "id:2026/2026-10 Walk", "--title", "Hike")
    assert "Rename 2026-10 Walk to 2026-10 Hike" in preview.out
    assert "--title Hike --confirm" in preview.out
    argv = _confirm_argv(
        cli("--json", "rename", "id:2026/2026-10 Walk", "--title", "Hike")
    )
    result = _ok(cli("--json", *argv))["result"]
    assert result["new_path"] == "2026/2026-10 Hike"
    dropped = cli("--json", "rename", "id:2026/2026-10 Hike", "--no-title")
    change = dropped.json()["result"]["change"]
    assert change == {"date": None, "title": None, "drop_title": True}
    out = cli("rename", "id:2026/2026-10 Hike", "--no-title", "--yes")
    assert out.code == 0, out
    assert (cli.roots.darkroom / "2026/2026-10/Camera").is_dir()


def test_nothing_to_do_asks_nothing_and_exits_zero(cli: Cli) -> None:
    cli.folder()
    out = cli("--json", "tidy", f"id:{CAMERA}")
    assert out.code == 0
    result = out.json()["result"]
    assert result["kind"] == "result"
    assert result["outcome"] == "ok"
    assert result["photos_moved"] == 0


# ---------------------------------------------------------------------------
# JSON envelope, structured errors, exit codes, no prompts
# ---------------------------------------------------------------------------


def test_not_set_up(cli: Cli, tmp_path: Path) -> None:
    out = io.StringIO()
    code = run(
        ["--json", "--config", str(tmp_path / "nowhere"), "inspect"],
        cwd=cli.home,
        stdout=out,
        stderr=io.StringIO(),
        logs_dir=cli.logs,
        data_dir=cli.data,
    )
    assert code == 4
    error = json.loads(out.getvalue())["error"]
    assert error["kind"] == "not_ready"
    assert "set up" in error["message"]
    assert (
        error["fix"] == "darkroom config set darkroom PATH showroom PATH archive PATH"
    )


def test_a_setting_at_fault(cli: Cli) -> None:
    cli.roots.darkroom.rmdir()
    out = cli("--json", "inspect")
    assert out.code == 4
    error = out.json()["error"]
    assert error["kind"] == "not_ready"
    assert "darkroom" in error["message"]
    assert error["fix"] == "darkroom config set darkroom PATH"


def test_an_unreadable_settings_file(cli: Cli) -> None:
    cli.settings_file.write_text("- not\n- a mapping\n", encoding="utf-8")
    out = cli("--json", "inspect")
    assert out.code == 4
    assert out.json()["error"]["kind"] == "not_ready"


def test_exit_code_failed(cli: Cli, monkeypatch: pytest.MonkeyPatch) -> None:
    cli.folder("a.jpg")

    def boom(*_a: object, **_k: object) -> None:
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(builtin_transfer.BuiltinTransfer, "run", boom)
    out = cli("--json", "archive", f"id:{CAMERA}", "--yes")
    assert out.code == 1
    error = out.json()["error"]
    assert error["kind"] == "failed"
    assert "disk on fire" in error["message"]


def test_a_program_that_will_not_start_is_a_failure(
    cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    camera = cli.folder()

    def refuse(_path: Path) -> None:
        raise OSError("no file manager")

    monkeypatch.setattr(os_external_apps.os, "startfile", refuse, raising=False)
    monkeypatch.setattr(
        os_external_apps.subprocess, "Popen", lambda *_a, **_k: refuse(camera)
    )
    out = cli("--json", "open", ".", cwd=camera)
    assert out.code == 1
    assert out.json()["error"]["kind"] == "failed"


def test_exit_code_usage(cli: Cli) -> None:
    assert cli("frobnicate").code == 2
    assert cli("new-batch", "Camera").code == 2


def test_archive_a_year(cli: Cli) -> None:
    cli.folder("a.jpg")
    out = cli("--json", "archive", "id:2026")
    assert out.code == 3
    assert out.json()["error"]["kind"] == "refused"


def test_archive_a_whole_batch(cli: Cli) -> None:
    cli.folder("a.jpg")
    walk = cli.folder("b.jpg", node_id="2026/2026-10 Walk/Phone").parent
    (walk / "loose.jpg").write_bytes(b"loose")
    preview = cli("archive", "id:2026/2026-10 Walk")
    assert "Devices: Camera, Phone" in preview.out
    assert "Left alone: 1" in preview.out
    out = cli("archive", "id:2026/2026-10 Walk", "--yes")
    assert "Archived 2026/2026-10 Walk: 2 files" in out.out
    assert [p.name for p in walk.iterdir()] == ["loose.jpg"]


def test_unknown_id(cli: Cli) -> None:
    cli.folder()
    out = cli("inspect", "id:1999")
    assert out.code == 5
    assert out.out == ""
    assert "1999" in out.err


def test_a_taken_rename_name_exits_three(cli: Cli) -> None:
    cli.folder()
    cli.folder(node_id="2026/2026-10 Hike/Camera")
    out = cli("--json", "rename", "id:2026/2026-10 Walk", "--title", "Hike", "--yes")
    assert out.code == 3
    error = out.json()["error"]
    assert error["kind"] == "refused"
    assert "2026-10 Hike" in error["message"]
    assert (cli.roots.darkroom / CAMERA).is_dir()


def test_refused_prepare_exits_three(cli: Cli) -> None:
    cli.folder()
    out = cli("cull", f"id:{CAMERA}")
    assert out.code == 3
    assert "cull" in out.err


def test_a_bad_date_exits_three(cli: Cli) -> None:
    out = cli("--json", "new-batch", "Drone", "--date", "next week")
    assert out.code == 3
    assert out.json()["error"]["kind"] == "refused"


def test_a_second_run_is_refused_while_one_holds_the_lock(cli: Cli) -> None:
    cli.folder("a.jpg")
    with RunLock(cli.data).held("tidy"):
        out = cli("--json", "archive", f"id:{CAMERA}", "--yes")
    assert out.code == 3
    error = out.json()["error"]
    assert error["kind"] == "busy"
    assert "tidy" in error["message"]
    assert (cli.roots.darkroom / CAMERA / "a.jpg").is_file()


def test_json_is_one_document_and_logs_stay_off_stdout(cli: Cli) -> None:
    cli.folder("a.jpg")
    out = cli("--json", "-vv", "archive", f"id:{CAMERA}", "--yes")
    assert out.code == 0
    assert json.loads(out.out)["command"] == "archive"


def test_yes_without_a_terminal(cli: Cli, monkeypatch: pytest.MonkeyPatch) -> None:
    camera = cli.folder("a.jpg")
    closed = io.StringIO()
    closed.close()
    monkeypatch.setattr(sys, "stdin", closed)
    out = cli("archive", ".", "--yes", cwd=camera)
    assert out.code == 0, out
    assert not camera.exists()


# ---------------------------------------------------------------------------
# Conflicts, progress and Ctrl+C
# ---------------------------------------------------------------------------

ARCHIVED = Path("2026/2026-10 Walk/Camera")


def _hundred_with_ten_archived(cli: Cli) -> Path:
    camera = cli.folder(*(f"{i:03}.jpg" for i in range(100)))
    archived = cli.roots.archive / ARCHIVED
    archived.mkdir(parents=True)
    for i in range(0, 100, 10):
        (archived / f"{i:03}.jpg").write_bytes(b"old")
    return camera


def test_preview_with_conflicts(cli: Cli) -> None:
    camera = _hundred_with_ten_archived(cli)
    out = cli("archive", ".", cwd=camera)
    assert out.code == 0
    assert "90 files, 0 already there, 10 clashes" in out.out
    assert "Clashes: 10" in out.out
    assert "000.jpg (taken by " in out.out
    plan = _ok(cli("--json", "archive", ".", "--on-conflict", "skip", cwd=camera))
    assert len(plan["result"]["clashes"]) == 10
    assert plan["result"]["confirm"][-4:-2] == ["--on-conflict", "skip"]


def test_conflicts_without_an_option(cli: Cli) -> None:
    camera = _hundred_with_ten_archived(cli)
    out = cli("--json", "archive", ".", "--yes", cwd=camera)
    assert out.code == 3
    document = out.json()
    assert document["error"]["kind"] == "refused"
    assert len(document["result"]["clashes"]) == 10
    assert len(list(camera.iterdir())) == 100
    text = cli("archive", ".", "--yes", cwd=camera).out
    assert text.startswith("refused: stopped: clashes, as chosen")
    assert "fix: choose with --on-conflict skip" in text


def test_archive_skipping_conflicts(cli: Cli) -> None:
    camera = _hundred_with_ten_archived(cli)
    out = cli("archive", ".", "--yes", "--on-conflict", "skip", cwd=camera)
    assert out.code == 0, out
    assert "skipped: 10 clash(es)" in out.out
    assert len(list(camera.iterdir())) == 10
    assert len(list((cli.roots.archive / ARCHIVED).iterdir())) == 100


def test_confirm_carries_the_conflict_option(cli: Cli) -> None:
    camera = _hundred_with_ten_archived(cli)
    argv = _confirm_argv(
        cli("--json", "archive", ".", "--on-conflict", "skip", cwd=camera)
    )
    out = cli(*argv)
    assert out.code == 0, out
    assert out.json()["result"]["skipped"] == 10


def test_replace_on_archive_is_a_usage_error(cli: Cli) -> None:
    camera = cli.folder("a.jpg")
    out = cli("--json", "archive", ".", "--on-conflict", "replace", cwd=camera)
    assert out.code == 2
    assert out.json()["error"]["kind"] == "usage"
    assert (
        cli("archive", ".", "--yes", "--on-conflict", "replace", cwd=camera).code == 2
    )
    assert cli("rename", f"id:{CAMERA}", "--on-conflict", "skip").code == 2


def test_republish_needs_a_choice(cli: Cli) -> None:
    camera = cli.folder("PUBLISH/a.jpg", "PUBLISH/b.jpg")
    showroom = cli.roots.showroom / "2026/2026-10 Walk"
    showroom.mkdir(parents=True)
    (showroom / "a.jpg").write_bytes(b"old")
    assert cli("publish", ".", "--yes", cwd=camera).code == 3
    assert (showroom / "a.jpg").read_bytes() == b"old"
    out = cli("publish", ".", "--yes", "--on-conflict", "replace", cwd=camera)
    assert out.code == 0, out
    assert (showroom / "a.jpg").read_bytes() == b"PUBLISH/a.jpg"
    assert list((camera / "PUBLISH").iterdir()) == []


class _Terminal(io.StringIO):
    def __init__(self) -> None:
        super().__init__()
        self._written = threading.Condition()

    def isatty(self) -> bool:
        return True

    def write(self, text: str) -> int:
        with self._written:
            length = super().write(text)
            self._written.notify_all()
            return length

    def wait_for(self, text: str) -> None:
        with self._written:
            assert self._written.wait_for(lambda: text in self.getvalue(), 10)


def _ctrl_c(monkeypatch: pytest.MonkeyPatch) -> Callable[[], None]:
    """Presses Ctrl+C from the run's thread, and returns once the job was
    asked to stop."""
    asked = threading.Event()
    real_stop = Jobs.stop

    def stop(jobs: Jobs, job_id: str):
        job = real_stop(jobs, job_id)
        asked.set()
        return job

    monkeypatch.setattr(Jobs, "stop", stop)

    def press() -> None:
        signal.raise_signal(signal.SIGINT)
        assert asked.wait(10)

    return press


def _run_with_stderr(cli: Cli, stderr: io.StringIO, *argv: str, cwd: Path) -> int:
    return run(
        ["--config", str(cli.config), *argv],
        cwd=cwd,
        stdout=io.StringIO(),
        stderr=stderr,
        logs_dir=cli.logs,
        data_dir=cli.data,
    )


def test_agent_run_writes_one_document_and_no_progress(cli: Cli) -> None:
    camera = cli.folder("a.jpg", "b.jpg")
    out = cli("--json", "archive", ".", "--yes", cwd=camera)
    assert out.code == 0
    assert json.loads(out.out)["result"]["outcome"] == "ok"
    assert "\r" not in out.err


def test_progress_on_a_terminal_shows_the_current_file(
    cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    camera = cli.folder("a.jpg", "b.jpg")
    stderr = _Terminal()
    real_move = builtin_transfer._move_file

    def slow(src: Path, dst: Path, **options: Any) -> None:
        stderr.wait_for(f"/2  {src.name}")  # as long as a copy: long enough
        real_move(src, dst, **options)

    monkeypatch.setattr(builtin_transfer, "_move_file", slow)
    code = _run_with_stderr(cli, stderr, "archive", ".", "--yes", cwd=camera)
    assert code == 0
    drawn = stderr.getvalue()
    assert f"\rarchive {CAMERA}: 0/2  a.jpg" in drawn
    assert f"archive {CAMERA}: 1/2  b.jpg" in drawn
    assert f"archive {CAMERA}: 2/2" in drawn
    assert drawn.endswith("\r")


def test_ctrl_c_stops_the_run_between_files(
    cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    camera = cli.folder(*(f"{i:03}.jpg" for i in range(10)))
    real_move = builtin_transfer._move_file
    press = _ctrl_c(monkeypatch)
    moved = 0

    def interrupted(src: Path, dst: Path, **options: Any) -> None:
        nonlocal moved
        if moved == 3:
            press()
        real_move(src, dst, **options)
        moved += 1

    monkeypatch.setattr(builtin_transfer, "_move_file", interrupted)
    out = cli("--json", "archive", ".", "--yes", cwd=camera)

    assert out.code == 130
    document = out.json()
    assert document["error"]["kind"] == "cancelled"
    result = document["result"]
    assert result["outcome"] == "cancelled"
    assert result["archived"] == 4
    assert result["not_reached"] == 6
    assert result["stopped"] == document["error"]["message"] == "you stopped it"
    assert "outcome" in result
    assert len(list((cli.roots.archive / ARCHIVED).iterdir())) == 4


def test_ctrl_c_too_late_to_stop_anything_is_not_a_cancel(
    cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    camera = cli.folder("a.jpg")
    real_move = builtin_transfer._move_file
    press = _ctrl_c(monkeypatch)

    def interrupted(src: Path, dst: Path, **options: Any) -> None:
        press()
        real_move(src, dst, **options)

    monkeypatch.setattr(builtin_transfer, "_move_file", interrupted)
    out = cli("--json", "archive", ".", "--yes", cwd=camera)

    assert out.code == 0
    result = out.json()["result"]
    assert (result["outcome"], result["stopped"]) == ("ok", None)


def test_ctrl_c_on_a_terminal_says_it_is_stopping(
    cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    camera = cli.folder("a.jpg", "b.jpg")
    stderr = _Terminal()
    real_move = builtin_transfer._move_file

    def interrupted(src: Path, dst: Path, **options: Any) -> None:
        signal.raise_signal(signal.SIGINT)
        stderr.wait_for("(stopping)")
        real_move(src, dst, **options)

    monkeypatch.setattr(builtin_transfer, "_move_file", interrupted)
    code = _run_with_stderr(cli, stderr, "archive", ".", "--yes", cwd=camera)
    assert code == 130
    drawn = stderr.getvalue()
    assert f"archive {CAMERA}: stopping after this file…" in drawn
    assert drawn.endswith("\r")


@pytest.mark.parametrize("output", [["--json"], []], ids=["json", "text"])
def test_ctrl_c_while_the_plan_is_checked_changes_nothing(
    cli: Cli, monkeypatch: pytest.MonkeyPatch, output: list[str]
) -> None:
    camera = cli.folder("PUBLISH/a.jpg")
    shown = cli.roots.showroom / "2026" / "2026-10 Walk" / "a.jpg"
    shown.parent.mkdir(parents=True)
    shown.write_bytes(b"x" * len("PUBLISH/a.jpg"))  # its size, not its content
    press = _ctrl_c(monkeypatch)
    real_compare = publish_recipe.same_content
    compared: list[Path] = []

    def interrupted(a: Path, b: Path, cancelled: Callable[[], bool]) -> bool:
        compared.append(a)
        if len(compared) == 2:  # the first is the preview, the second the job
            press()
        return real_compare(a, b, cancelled)

    monkeypatch.setattr(publish_recipe, "same_content", interrupted)
    argv = [*output, "publish", ".", "--yes", "--on-conflict", "replace"]
    out = cli(*argv, cwd=camera)

    assert out.code == 130, out
    assert (camera / "PUBLISH" / "a.jpg").exists()
    assert shown.read_bytes() == b"x" * len("PUBLISH/a.jpg")
    assert not (cli.logs / "runs").exists()
    message = "you stopped it; nothing was changed"
    if output:
        document = out.json()
        assert document["error"] == {"kind": "cancelled", "message": message}
        assert document["result"]["action"] == "publish"
    else:
        assert out.out == f"cancelled: {message}\n"


def test_a_file_that_could_not_be_moved_is_reported(
    cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    camera = cli.folder("a.jpg", "b.jpg")
    real = builtin_transfer._move_file

    def locked(src: Path, dst: Path, **options: Any) -> None:
        if src.name == "b.jpg":
            raise PermissionError("locked")
        real(src, dst, **options)

    monkeypatch.setattr(builtin_transfer, "_move_file", locked)
    out = cli("--json", "archive", ".", "--yes", cwd=camera)
    assert out.code == 1, out
    result = out.json()["result"]
    assert result["outcome"] == "failed"
    assert result["archived"] == 1
    assert [Path(f["file"]).name for f in result["failed"]] == ["b.jpg"]

    text = cli("archive", ".", "--yes", cwd=camera)
    assert "failed: 1 file(s)" in text.out


def test_a_changing_run_leaves_its_own_log(cli: Cli) -> None:
    camera = cli.folder("a.jpg")
    assert cli("tidy", ".", "--yes", cwd=camera).code == 0
    assert [p for p in (cli.logs / "runs").iterdir() if "_tidy_" in p.name]


def test_another_letter_case_is_spelled_as_on_disk(cli: Cli) -> None:
    cli.folder("PUBLISH/a.jpg", node_id="2026/2026-12/Phone")
    typed = "id:2026/2026-12/phone"
    preview = _ok(cli("--json", "publish", typed))["result"]
    assert preview["id"] == "2026/2026-12/Phone"
    assert preview["confirm"][-3] == "id:2026/2026-12/Phone"
    opened = cli("publish", typed, "--yes")
    assert opened.code == 0, opened
    assert "2026/2026-12/Phone" in opened.out
    album = cli.roots.showroom / "2026/2026-12"
    assert [p.name for p in album.iterdir()] == ["a.jpg"]


def test_a_new_batch_names_the_device_as_spelled_on_disk(cli: Cli) -> None:
    cli.folder(node_id="2026/2026-12/Phone")
    out = _ok(cli("--json", "new-batch", "phone", "--date", "2027-01"))
    assert out["result"]["path"] == "2027/2027-01"
    assert out["result"]["added"] == ["Phone"]


def test_an_archive_with_only_clashes_names_them(cli: Cli) -> None:
    camera = cli.folder("a.jpg")
    archived = cli.roots.archive / ARCHIVED
    archived.mkdir(parents=True)
    (archived / "a.jpg").write_bytes(b"old")
    out = cli("archive", ".", cwd=camera)
    assert out.code == 3
    assert out.out.startswith("refused: stopped: clashes, as chosen")
    assert "Clashes: 1\n" in out.out
    assert f"{CAMERA}/a.jpg (taken by " in out.out


def test_an_archive_with_only_blocked_files_names_what_blocks(cli: Cli) -> None:
    camera = cli.folder("PHOTOS/a.jpg")
    archived = cli.roots.archive / ARCHIVED
    archived.mkdir(parents=True)
    (archived / "PHOTOS").write_bytes(b"a file")
    out = cli("archive", ".", cwd=camera)
    assert out.code == 3
    assert "Blocked: 1\n" in out.out
    assert "keeps 1 file(s) out" in out.out


@pytest.mark.parametrize(
    ("command", "files", "taken"),
    [
        ("tidy", ("a.jpg", "PHOTOS/a.jpg"), None),
        ("publish", ("PUBLISH/a.jpg",), "2026/2026-10 Walk/a.jpg"),
    ],
)
def test_a_run_refused_for_clashes_names_them(
    cli: Cli, command: str, files: tuple[str, ...], taken: str | None
) -> None:
    camera = cli.folder(*files)
    if taken:
        (cli.roots.showroom / taken).parent.mkdir(parents=True)
        (cli.roots.showroom / taken).write_bytes(b"old")
    out = cli(command, ".", "--yes", cwd=camera)
    assert out.code == 3
    assert "Clashes: 1\n" in out.out
    assert "a.jpg" in out.out


def test_the_rclone_transfer_is_refused_until_it_is_built(cli: Cli) -> None:
    out = cli("config", "set", "transfer", "rclone")
    assert out.code == 3, out
    assert "set transfer to builtin" in out.err
    assert _ok(cli("--json", "status"))["result"]["status"] == "ready"


def test_a_stored_rclone_transfer_is_reported_with_its_fix(cli: Cli) -> None:
    write_config(cli.settings_file, cli.roots, transfer="rclone")
    status = cli("status")
    assert status.code == 0
    assert "status: invalid" in status.out
    assert "set transfer to builtin" in status.out
    refused = cli("tidy", "id:")
    assert refused.code == 4
    assert "fix: darkroom config set transfer builtin" in refused.err
    assert cli("config", "set", "transfer", "builtin").code == 0
    assert _ok(cli("--json", "status"))["result"]["status"] == "ready"


def test_a_new_device_joins_the_devices_in_the_settings(cli: Cli) -> None:
    cli("config", "set", "devices", "Camera")
    argv = ("new-batch", "Drone", "--date", "2027-01")
    assert "Added to your devices: Drone" in cli(*argv).out
    assert cli("config", "get", "devices").out.strip() == "Camera"

    assert cli(*argv, "--yes").code == 0
    assert cli("config", "get", "devices").out.strip() == "Camera, Drone"


def test_a_project_folder_is_archived_but_never_tidied(cli: Cli) -> None:
    cli.folder("a.jpg")
    resolve = (cli.roots.darkroom / CAMERA).parent / "Resolve"
    resolve.mkdir()
    (resolve / "clip.mp4").write_bytes(b"clip")
    cli("config", "set", "devices", "Camera")

    refused = cli("tidy", ".", cwd=resolve)
    assert refused.code == 3
    assert "Resolve is not one of your devices" in refused.err
    preview = cli("archive", "..", cwd=resolve)
    assert "Project folders: Resolve" in preview.out


@pytest.mark.parametrize(
    ("fault", "code", "words"),
    [
        ("read only", 3, "the settings cannot be written"),
        ("garbled", 4, "the settings cannot be read"),
    ],
)
def test_a_new_device_the_settings_cannot_keep_makes_no_batch(
    cli: Cli, monkeypatch: pytest.MonkeyPatch, fault: str, code: int, words: str
) -> None:
    cli("config", "set", "devices", "Camera")
    file = cli.settings_file
    store = StartingBatch._store_devices

    def broken_after_planning(starting, devices):
        if fault == "garbled":
            file.write_text("devices: [")
        else:
            file.chmod(stat.S_IREAD)
        return store(starting, devices)

    monkeypatch.setattr(StartingBatch, "_store_devices", broken_after_planning)
    try:
        out = cli("new-batch", "Drone", "--date", "2027-01", "--yes")
    finally:
        file.chmod(stat.S_IREAD | stat.S_IWRITE)

    assert out.code == code, out
    assert words in out.out + out.err
    assert "Traceback" not in out.err
    assert not (cli.roots.darkroom / "2027").exists()


def test_a_new_batch_without_a_device_is_for_the_main_one(cli: Cli) -> None:
    nobody = cli("new-batch", "--date", "2027-01")
    assert nobody.code == 2
    assert "config set devices" in nobody.err
    cli("config", "set", "devices", "Phone, Camera")
    assert cli("new-batch", "--date", "2027-01").code == 0
    made = cli.roots.darkroom / "2027" / "2027-01"
    assert [p.name for p in made.iterdir()] == ["Phone"]


def test_inspect_says_what_cannot_be_read(
    cli: Cli, monkeypatch: pytest.MonkeyPatch
) -> None:
    camera = cli.folder("a.jpg")
    scandir = os.scandir

    def refusing(path="."):
        if isinstance(path, str | os.PathLike) and Path(path) == camera:
            raise PermissionError(errno.EACCES, "Permission denied", str(path))
        return scandir(path)

    monkeypatch.setattr(os, "scandir", refusing)

    result = _ok(cli("--json", "inspect", f"id:{CAMERA}"))["result"]
    assert (result["total"], result["problem"]) == (None, "no permission")
    refused = cli("--json", "publish", f"id:{CAMERA}")
    assert refused.code == 3
    assert "cannot be read: no permission" in refused.out
