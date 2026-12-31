"""Contract: app/command-line targets (ids, darkroom paths, bare targets)."""

from pathlib import Path

import pytest

from cli.conftest import BATCH, Cli
from photo_darkroom_manager.cli._targets import (
    AmbiguousTargetError,
    OutsideDarkroomError,
    device_name,
    resolve,
)


def _target(cli: Cli, *argv: str, cwd: Path | None = None) -> str:
    """Darkroom path a command addressed, from its JSON output."""
    out = cli("--json", *argv, cwd=cwd)
    assert out.code == 0, out
    return out.json()["result"]["id"]


def test_inside_a_batch_folder(cli: Cli) -> None:
    batch = cli.batch("a.jpg")
    assert _target(cli, "archive", ".", cwd=batch) == BATCH


def test_id_from_anywhere(cli: Cli) -> None:
    cli.batch()
    assert _target(cli, "inspect", "id:Camera/2026") == "Camera/2026"


def test_tab_completed_folder_name(cli: Cli) -> None:
    batch = cli.batch()
    assert _target(cli, "inspect", "2026-10 Walk", cwd=batch.parent) == BATCH


def test_ambiguous_target(cli: Cli) -> None:
    cli.batch()
    other = cli.batch("Camera/x.jpg", node_id="Phone/2026/2026-10 x")
    out = cli("--json", "inspect", "Camera", cwd=other)
    assert out.code == 3
    error = out.json()["error"]
    assert error["kind"] == "ambiguous"
    assert "id:Camera" in error["fix"]
    assert "./Camera" in error["fix"]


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
    cli.batch()
    assert _target(cli, "inspect", "id:") == ""


def test_a_new_batch_names_its_device_by_name_or_path(cli: Cli) -> None:
    cli.batch()
    darkroom = cli.roots.darkroom
    assert device_name("Drone", cli.home, darkroom) == "Drone"
    assert device_name("id:Camera", cli.home, darkroom) == "Camera"
    assert device_name(str(darkroom / "Camera"), cli.home, darkroom) == "Camera"
    with pytest.raises(OutsideDarkroomError):
        device_name(str(darkroom / "Camera" / "2026"), cli.home, darkroom)


@pytest.mark.internal
def test_bare_name_that_is_only_an_id(cli: Cli) -> None:
    cli.batch()
    assert _target(cli, "inspect", "Camera/2026") == "Camera/2026"


@pytest.mark.internal
def test_bare_name_that_is_neither_stays_an_id(cli: Cli) -> None:
    assert resolve("Drone", cli.home, cli.roots.darkroom).as_posix() == "Drone"


@pytest.mark.internal
def test_same_folder_both_ways_is_not_ambiguous(cli: Cli) -> None:
    cli.batch()
    path = resolve("Camera", cli.roots.darkroom, cli.roots.darkroom)
    assert path.as_posix() == "Camera"


@pytest.mark.internal
def test_ambiguity_names_both_readings(cli: Cli) -> None:
    cli.batch()
    other = cli.batch("Camera/x.jpg", node_id="Phone/2026/2026-10 x")
    with pytest.raises(AmbiguousTargetError) as exc:
        resolve("Camera", other, cli.roots.darkroom)
    assert exc.value.as_id.as_posix() == "Camera"
    assert exc.value.as_path.as_posix() == "Phone/2026/2026-10 x/Camera"
