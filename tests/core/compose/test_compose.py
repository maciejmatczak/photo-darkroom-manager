"""The composition root: what build_core and open_setup wire together."""

from pathlib import Path

import pytest

from core.conftest import carry_out
from photo_darkroom_manager.core import (
    NOT_SET_UP,
    AddDevices,
    Archive,
    ArchivePreview,
    BatchDate,
    Change,
    CommandTemplate,
    Job,
    NameChange,
    NewBatch,
    NewBatchPreview,
    NotReady,
    Publish,
    PublishPreview,
    Rename,
    RenamePreview,
    Settings,
    Tidy,
    TidyPreview,
    build_core,
    darkroom_path,
    open_jobs,
    open_setup,
)
from photo_darkroom_manager.core.compose import Core

WALK = darkroom_path("2026/2026-10 Walk")
CAMERA = WALK / "Camera"


def _settings(
    tmp_path: Path,
    cull_command: CommandTemplate | None = None,
    edit_command: CommandTemplate | None = None,
) -> Settings:
    darkroom, showroom, archive = (
        tmp_path / name for name in ("darkroom", "showroom", "archive")
    )
    for folder in (darkroom, showroom, archive):
        folder.mkdir(parents=True)
    return Settings(darkroom, showroom, archive, cull_command, edit_command)


def test_settings_with_problems_are_refused_before_anything_is_built(
    tmp_path: Path,
) -> None:
    settings = Settings(tmp_path / "gone", tmp_path / "show", tmp_path / "arch")
    with pytest.raises(NotReady) as refused:
        build_core(
            settings,
            open_setup(tmp_path / "config", tmp_path / "data"),
            tmp_path / "logs",
            tmp_path / "data",
        )
    assert "darkroom" in refused.value.problems
    assert not (tmp_path / "data").exists()


def test_the_jobs_given_run_the_changes_and_after_follows_them(
    tmp_path: Path,
) -> None:
    jobs = open_jobs(tmp_path / "data")
    followed: list[Job] = []
    settings = _settings(tmp_path)
    core = build_core(
        settings,
        open_setup(tmp_path / "config", tmp_path / "data"),
        tmp_path / "logs",
        jobs=jobs,
        after=followed.append,
    )
    change = NewBatch(("Camera",), BatchDate(2026, 10))

    job = core.start_job(change, core.preview(change).fingerprint)
    job = jobs.wait(job.id, timeout=30)

    assert core.jobs is jobs
    assert [(j.id, j.report) for j in followed] == [(job.id, job.report)]


@pytest.mark.parametrize(
    ("change", "preview"),
    [
        (Tidy(CAMERA), TidyPreview),
        (Publish(CAMERA), PublishPreview),
        (Archive(CAMERA), ArchivePreview),
        (Rename(WALK, NameChange(title="Hike")), RenamePreview),
        (NewBatch(("Camera",), BatchDate(2027, 1)), NewBatchPreview),
        (AddDevices(WALK, ("Phone",)), NewBatchPreview),
    ],
)
def test_each_change_is_planned_by_its_use_case(
    tmp_path: Path, change: Change, preview: type
) -> None:
    settings = _settings(tmp_path)
    (settings.darkroom / CAMERA).mkdir(parents=True)
    core = build_core(
        settings,
        open_setup(tmp_path / "config", tmp_path / "data"),
        tmp_path / "logs",
        tmp_path / "data",
    )
    assert type(core.preview(change)) is preview


def test_overview_knows_whether_culling_and_editing_are_set(tmp_path: Path) -> None:
    off = build_core(
        _settings(tmp_path / "a"),
        open_setup(tmp_path / "config", tmp_path / "data"),
        tmp_path / "l",
        tmp_path / "d",
    )
    assert (off.overview.culling, off.overview.editing) == (False, False)
    on = build_core(
        _settings(
            tmp_path / "b",
            cull_command=CommandTemplate("cull {folder}"),
            edit_command=CommandTemplate("edit {folder}"),
        ),
        open_setup(tmp_path / "config", tmp_path / "data"),
        tmp_path / "l",
        tmp_path / "d",
    )
    assert (on.overview.culling, on.overview.editing) == (True, True)
    assert on.opening.culling_enabled and on.opening.editing_enabled


def test_a_built_core_runs_a_use_case_on_real_folders(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    camera = settings.darkroom / "2026" / "2026-10 Walk" / "Camera"
    camera.mkdir(parents=True)
    (camera / "a.jpg").write_bytes(b"a")
    core = build_core(
        settings,
        open_setup(tmp_path / "config", tmp_path / "data"),
        tmp_path / "logs",
        tmp_path / "data",
    )
    path = core.overview.darkroom().children[0].children[0].children[0].path
    preview = core.preview(Tidy(path))
    assert preview.photos == 1 and preview.needs_confirmation

    report = carry_out(core, Tidy(path))
    assert report.photos_moved == 1
    assert (camera / "PHOTOS" / "a.jpg").is_file()
    assert isinstance(core, Core)


def test_open_setup_keeps_the_settings_in_the_given_folder(tmp_path: Path) -> None:
    setup = open_setup(tmp_path / "config")
    assert setup.current() is None
    assert setup.state() == NOT_SET_UP
    settings = _settings(tmp_path)
    assert setup.store(settings).ready
    assert open_setup(tmp_path / "config").current() == settings


def test_without_folders_given_the_user_s_own_are_used(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    assert open_setup().store(settings).ready
    assert (tmp_path / "config" / "config.yaml").is_file()

    camera = settings.darkroom / "2026" / "2026-10 Walk" / "Camera"
    camera.mkdir(parents=True)
    (camera / "a.jpg").write_bytes(b"a")
    core = build_core(settings, open_setup())
    path = core.overview.darkroom().children[0].children[0].children[0].path
    carry_out(core, Tidy(path))
    assert any((tmp_path / "logs" / "runs").iterdir())
    assert (tmp_path / "data").is_dir()
