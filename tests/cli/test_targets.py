"""Contract: app/command-line targets (ids, darkroom paths, bare targets)."""

from pathlib import Path

import pytest

from cli.conftest import CAMERA, Cli
from photo_darkroom_manager.cli._targets import (
    AmbiguousTargetError,
    resolve,
)


def _target(cli: Cli, *argv: str, cwd: Path | None = None) -> str:
    """Darkroom path a command addressed, from its JSON output."""
    out = cli("--json", *argv, cwd=cwd)
    assert out.code == 0, out
    return out.json()["result"]["id"]


def test_inside_a_batch_folder(cli: Cli) -> None:
    camera = cli.folder("a.jpg")
    assert _target(cli, "archive", ".", cwd=camera) == CAMERA


def test_id_from_anywhere(cli: Cli) -> None:
    cli.folder()
    assert _target(cli, "inspect", "id:2026/2026-10 Walk") == "2026/2026-10 Walk"


def test_tab_completed_folder_name(cli: Cli) -> None:
    camera = cli.folder()
    assert _target(cli, "inspect", "Camera", cwd=camera.parent) == CAMERA


def _two_readings(cli: Cli) -> Path:
    """A device's folder holding a folder called 2026, like the year."""
    cli.folder()
    return cli.folder("2026/x.jpg", node_id="2026/2026-10 x/Phone")


def test_ambiguous_target(cli: Cli) -> None:
    out = cli("--json", "inspect", "2026", cwd=_two_readings(cli))
    assert out.code == 3
    error = out.json()["error"]
    assert error["kind"] == "ambiguous"
    assert "id:2026" in error["fix"]
    assert "./2026" in error["fix"]


def test_showroom_path(cli: Cli) -> None:
    showroom = cli.roots.showroom / "2026"
    showroom.mkdir()
    out = cli("--json", "inspect", str(showroom))
    assert out.code == 5
    error = out.json()["error"]
    assert error["kind"] == "outside_darkroom"
    assert str(showroom) in error["message"]
    assert str(cli.roots.darkroom) in error["message"]


def test_an_id_that_climbs_out_is_outside(cli: Cli) -> None:
    out = cli("--json", "inspect", "id:../elsewhere")
    assert out.code == 5
    assert out.json()["error"]["kind"] == "outside_darkroom"


def test_empty_id_is_the_darkroom(cli: Cli) -> None:
    cli.folder()
    assert _target(cli, "inspect", "id:") == ""


@pytest.mark.internal
def test_bare_name_that_is_only_an_id(cli: Cli) -> None:
    cli.folder()
    assert _target(cli, "inspect", "2026/2026-10 Walk") == "2026/2026-10 Walk"


@pytest.mark.internal
def test_bare_name_that_is_neither_stays_an_id(cli: Cli) -> None:
    assert resolve("Drone", cli.home, cli.roots.darkroom).as_posix() == "Drone"


@pytest.mark.internal
def test_same_folder_both_ways_is_not_ambiguous(cli: Cli) -> None:
    cli.folder()
    path = resolve("2026", cli.roots.darkroom, cli.roots.darkroom)
    assert path.as_posix() == "2026"


@pytest.mark.internal
def test_ambiguity_names_both_readings(cli: Cli) -> None:
    other = _two_readings(cli)
    with pytest.raises(AmbiguousTargetError) as exc:
        resolve("2026", other, cli.roots.darkroom)
    assert exc.value.as_id.as_posix() == "2026"
    assert exc.value.as_path.as_posix() == "2026/2026-10 x/Phone/2026"
