"""The composition root: ``open_core``, and the ``Core`` it puts together."""

import shutil
import subprocess
import sys
import threading
from dataclasses import replace
from pathlib import Path

import pytest
from conftest import Roots, write_config

from core.conftest import carry_out
from photo_darkroom_manager.core import (
    NOT_SET_UP,
    AddDevices,
    Archive,
    ArchivePreview,
    BatchDate,
    Change,
    CommandTemplate,
    Core,
    DeviceNames,
    Fingerprint,
    FolderKind,
    FolderView,
    JobOutcome,
    JobsClosed,
    NameChange,
    NewBatch,
    NewBatchPreview,
    NoSuchFolder,
    NotReady,
    OnClash,
    Phase,
    PlanChanged,
    Publish,
    PublishPreview,
    Rename,
    RenamePreview,
    RunInProgress,
    Settings,
    SettingTexts,
    Tidy,
    TidyPreview,
    darkroom_path,
    open_core,
)
from photo_darkroom_manager.core.adapters import builtin_transfer
from photo_darkroom_manager.core.application.overview import Overview
from photo_darkroom_manager.core.domain.tidy_recipe import TidyRecipe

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


def _open(tmp_path: Path) -> Core:
    return open_core(tmp_path / "config", tmp_path / "data", tmp_path / "logs")


def _set_up(tmp_path: Path, settings: Settings) -> Core:
    core = _open(tmp_path)
    core.settings.store(settings)
    return core


def _photo(darkroom: Path, name: str = "a.jpg", folder: Path = Path(CAMERA)) -> Path:
    file = darkroom / folder / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(name)
    return file


def _photos(view: FolderView) -> int:
    assert view.total is not None
    return view.total.photos


def _fresh(settings: Settings, tmp_path: Path) -> FolderView:
    """The darkroom as another program, which knows nothing yet, reads it."""
    return _open(tmp_path).darkroom.tree()


def _versions(core: Core) -> tuple[int, int]:
    return core.settings.version, core.darkroom.version


def _end(core: Core, job_id: str):
    job = core.jobs.wait(job_id, timeout=30)
    assert job.phase is Phase.ENDED
    return job


def _start(core: Core, change: Change):
    return core.start_job(change, core.preview(change).fingerprint)


# ---------------------------------------------------------------------------
# Opening
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "stored",
    [None, "- not a mapping", "darkroom: [", "darkroom: /nowhere\n"],
    ids=["not set up", "not a mapping", "not YAML", "missing settings"],
)
def test_opening_fails_for_no_settings_and_makes_nothing(
    tmp_path: Path, stored: str | None
) -> None:
    if stored:
        (tmp_path / "config").mkdir()
        (tmp_path / "config" / "config.yaml").write_text(stored)
    before = sorted(tmp_path.rglob("*"))
    threads = threading.active_count()

    core = _open(tmp_path)

    assert sorted(tmp_path.rglob("*")) == before
    assert threading.active_count() == threads
    assert core.jobs.current() is None
    assert core.settings.state().ready is False
    assert core.settings.to_edit().stored is (stored is not None)


def test_opening_reads_neither_the_settings_nor_the_darkroom(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _set_up(tmp_path, _settings(tmp_path))

    def read(*_args: object) -> None:
        raise AssertionError("read on opening")

    monkeypatch.setattr(Path, "read_bytes", read)
    monkeypatch.setattr(Overview, "folder", read)

    _open(tmp_path)


@pytest.mark.parametrize(
    "ask",
    [
        lambda core: core.preview(Tidy(CAMERA)),
        lambda core: core.start_job(Tidy(CAMERA), Fingerprint("agreed")),
        lambda core: core.darkroom.tree(),
        lambda core: core.darkroom.read(),
        lambda core: core.darkroom.read(CAMERA),
        lambda core: core.darkroom.actions(),
        lambda core: core.known_devices(),
        lambda core: core.opening,
        lambda core: core.whereabouts,
    ],
    ids=[
        "preview",
        "job",
        "tree",
        "read",
        "read a folder",
        "actions",
        "devices",
        "opening",
        "whereabouts",
    ],
)
def test_what_needs_settings_is_refused_without_them(tmp_path: Path, ask) -> None:
    core = _open(tmp_path)

    with pytest.raises(NotReady) as refused:
        ask(core)

    assert refused.value.problems == {"settings": "not set up yet"}
    assert core.jobs.current() is None


def test_settings_with_problems_are_refused_before_anything_is_made(
    tmp_path: Path,
) -> None:
    (tmp_path / "config").mkdir()
    roots = Roots(tmp_path / "gone", tmp_path / "show", tmp_path / "arch")
    write_config(tmp_path / "config" / "config.yaml", roots)
    core = _open(tmp_path)

    with pytest.raises(NotReady) as refused:
        core.start_job(Tidy(CAMERA), Fingerprint("agreed"))

    assert "darkroom" in refused.value.problems
    assert not (tmp_path / "data").exists()


def test_a_core_opened_before_set_up_sees_it_done_by_another_program(
    tmp_path: Path,
) -> None:
    core = _open(tmp_path)
    assert core.settings.state() == NOT_SET_UP
    with pytest.raises(NotReady):
        core.darkroom.tree()
    versions = _versions(core)
    settings = _settings(tmp_path)
    _photo(settings.darkroom)

    subprocess.run(
        [
            sys.executable,
            "-m",
            "photo_darkroom_manager.cli",
            "--config",
            str(tmp_path / "config"),
            "config",
            "set",
            "darkroom",
            str(settings.darkroom),
            "showroom",
            str(settings.showroom),
            "archive",
            str(settings.archive),
        ],
        check=True,
        capture_output=True,
    )

    assert _photos(core.darkroom.tree()) == 1
    assert all(now > then for now, then in zip(_versions(core), versions, strict=True))
    assert core.settings.state().ready


# ---------------------------------------------------------------------------
# Which settings hold now
# ---------------------------------------------------------------------------


def _two_darkrooms(tmp_path: Path) -> tuple[Settings, Settings]:
    """Settings for a darkroom with one photo, and for another with two."""
    one = _settings(tmp_path / "one")
    two = replace(one, darkroom=tmp_path / "two")
    _photo(one.darkroom)
    _photo(two.darkroom)
    _photo(two.darkroom, "b.jpg")
    return one, two


def _edit_by_hand(tmp_path: Path, settings: Settings) -> None:
    write_config(
        tmp_path / "config" / "config.yaml",
        Roots(settings.darkroom, settings.showroom, settings.archive),
    )


def test_a_file_edited_by_hand_takes_effect_at_the_next_call(tmp_path: Path) -> None:
    one, two = _two_darkrooms(tmp_path)
    core = _set_up(tmp_path, one)
    assert _photos(core.darkroom.tree()) == 1
    versions = _versions(core)

    _edit_by_hand(tmp_path, two)

    assert _photos(core.darkroom.tree()) == 2
    assert all(now > then for now, then in zip(_versions(core), versions, strict=True))
    assert core.preview(Tidy(CAMERA)).photos == 2


def test_the_same_settings_written_again_change_nothing(tmp_path: Path) -> None:
    one, _ = _two_darkrooms(tmp_path)
    core = _set_up(tmp_path, one)
    core.darkroom.tree()
    opening = core.opening
    versions = _versions(core)

    _edit_by_hand(tmp_path, one)
    core.darkroom.tree()

    assert core.opening is opening
    assert _versions(core) == versions


def test_a_save_takes_effect_at_the_next_call(tmp_path: Path) -> None:
    one, two = _two_darkrooms(tmp_path)
    core = _set_up(tmp_path, one)
    core.darkroom.tree()
    versions = _versions(core)
    texts = core.settings.to_edit().texts

    saved = core.settings.save_texts(replace(texts, darkroom=str(two.darkroom)))

    assert saved.darkroom_changed
    assert all(now > then for now, then in zip(_versions(core), versions, strict=True))
    assert _photos(core.darkroom.tree()) == 2


def test_saving_says_whether_the_darkroom_is_another_than_the_one_in_use(
    tmp_path: Path,
) -> None:
    one, two = _two_darkrooms(tmp_path)
    core = _open(tmp_path)
    texts = SettingTexts(str(one.darkroom), str(one.showroom), str(one.archive))

    assert core.settings.save_texts(texts).darkroom_changed  # none was in use
    core.darkroom.tree()
    again = replace(texts, cull_command='cull "{folder}"')
    assert not core.settings.save_texts(again).darkroom_changed
    core.darkroom.tree()
    other = replace(texts, darkroom=str(two.darkroom))
    assert core.settings.save_texts(other).darkroom_changed


def test_a_file_edited_during_a_job_does_not_change_that_job(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    one, two = _two_darkrooms(tmp_path)
    core = _set_up(tmp_path, one)
    core.darkroom.tree()
    move = builtin_transfer._make

    def edited_meanwhile(*args):
        _edit_by_hand(tmp_path, two)
        return move(*args)

    monkeypatch.setattr(builtin_transfer, "_make", edited_meanwhile)
    job = _end(core, _start(core, Tidy(CAMERA)).id)

    assert job.outcome is JobOutcome.DONE
    assert (one.darkroom / CAMERA / "PHOTOS" / "a.jpg").is_file()
    assert (two.darkroom / CAMERA / "a.jpg").is_file()
    assert core.darkroom.tree() == _fresh(two, tmp_path)
    assert _photos(core.darkroom.tree()) == 2


def test_a_save_and_job_starts_racing_never_work_in_the_darkroom_left(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Many times over: whatever a job moves is in the darkroom stored at that
    moment, and one of the two is refused or they take turns."""
    one = _settings(tmp_path / "one")
    two = replace(one, darkroom=tmp_path / "two")
    two.darkroom.mkdir()
    core = _set_up(tmp_path, one)
    other_program = _open(tmp_path)
    move = builtin_transfer._make
    wrong: list[Path] = []

    def watched(planned, *args):
        stored = other_program.settings.current()
        assert stored is not None
        if not planned.source.is_relative_to(stored.darkroom):
            wrong.append(planned.source)
        return move(planned, *args)

    monkeypatch.setattr(builtin_transfer, "_make", watched)
    came_to: set[str] = set()
    for round_ in range(60):
        here, there = (one, two) if round_ % 2 == 0 else (two, one)
        for settings in (here, there):
            shutil.rmtree(settings.darkroom / CAMERA, ignore_errors=True)
            _photo(settings.darkroom)
        core.settings.store(here)
        agreed = core.preview(Tidy(CAMERA)).fingerprint
        together = threading.Barrier(2)
        saved: list[bool] = []

        def save(settings: Settings, together: threading.Barrier, saved: list) -> None:
            texts = SettingTexts(
                str(settings.darkroom),
                str(settings.showroom),
                str(settings.archive),
            )
            together.wait(10)
            try:
                core.settings.save_texts(texts)
            except RunInProgress:
                saved.append(False)
            else:
                saved.append(True)

        saving = threading.Thread(target=save, args=(there, together, saved))
        saving.start()
        together.wait(10)
        try:
            job = _end(core, core.start_job(Tidy(CAMERA), agreed).id)
        except RunInProgress:
            came_to.add("refused to start")
            job = None
        saving.join(10)

        assert saved
        if job is None:
            assert saved == [True]
        elif job.outcome is JobOutcome.DONE:
            came_to.add("done")
            assert (here.darkroom / CAMERA / "PHOTOS" / "a.jpg").is_file()
        else:  # planned after the save: not what was agreed to
            came_to.add("refused")
            assert isinstance(job.error, PlanChanged)
        assert (there.darkroom / CAMERA / "a.jpg").is_file()

    assert wrong == []
    assert "done" in came_to or "refused" in came_to


# ---------------------------------------------------------------------------
# The known darkroom and jobs
# ---------------------------------------------------------------------------


def _messy(darkroom: Path) -> None:
    camera = Path(CAMERA)
    for name in (
        "a.jpg",
        "a.xmp",
        "clip.mp4",
        "PHOTOS/shot.mov",
        "VIDEOS/still.jpg",
        "day two/b.jpg",
        "day two/PHOTOS/c.mp4",
        "PUBLISH/a.jpg",
        "z.jpg",
    ):
        _photo(darkroom, name, camera)
    (darkroom / camera / "PHOTOS" / "z.jpg").write_text("other")  # a clash
    _photo(darkroom, "p.jpg", Path(WALK) / "Phone")


@pytest.mark.parametrize(
    "folder",
    [
        CAMERA,
        CAMERA / "PHOTOS",
        CAMERA / "VIDEOS",
        CAMERA / "day two",
        CAMERA / "day two" / "PHOTOS",
    ],
)
def test_what_is_known_after_a_job_is_as_read_fresh(
    tmp_path: Path, folder: Path
) -> None:
    settings = _settings(tmp_path)
    _messy(settings.darkroom)
    core = _set_up(tmp_path, settings)
    before = core.darkroom.tree()
    version = core.darkroom.version

    report = carry_out(core, Tidy(darkroom_path(folder.as_posix())), OnClash.SKIP)

    assert report.files_moved > 0
    assert core.darkroom.tree() == _fresh(settings, tmp_path) != before
    assert core.darkroom.version > version


def test_the_darkroom_is_up_to_date_before_a_job_gives_its_turn_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    _photo(settings.darkroom)
    core = _set_up(tmp_path, settings)
    core.darkroom.tree()
    version = core.darkroom.version
    seen: list[tuple[int, int, str | None]] = []
    update = core.darkroom.update

    def watched(changed):
        update(changed)
        going_on = core.jobs.going_on()
        tree = core.darkroom.tree()
        job = core.jobs.current()
        assert job is not None and job.phase is not Phase.ENDED
        seen.append(
            (
                tree.untidy_total,
                core.darkroom.version - version,
                going_on.action if going_on else None,
            )
        )

    monkeypatch.setattr(core.darkroom, "update", watched)
    carry_out(core, Tidy(CAMERA))

    assert seen == [(0, 1, "tidy")]


def test_devices_joined_by_a_job_are_known_when_it_ends(tmp_path: Path) -> None:
    settings = replace(_settings(tmp_path), devices=DeviceNames("Camera"))
    _photo(settings.darkroom)
    (settings.darkroom / WALK / "Drone").mkdir()
    core = _set_up(tmp_path, settings)
    assert {c.kind for c in core.darkroom.tree(WALK).children} == {
        FolderKind.DEVICE,
        FolderKind.PROJECT,
    }
    versions = _versions(core)
    change = NewBatch(("Drone",), BatchDate(2026, 11))

    job = _end(core, _start(core, change).id)

    assert job.report.joins_settings == ("Drone",)
    assert all(now > then for now, then in zip(_versions(core), versions, strict=True))
    assert core.known_devices().names == ("Camera", "Drone")
    assert {c.kind for c in core.darkroom.tree(WALK).children} == {FolderKind.DEVICE}


@pytest.mark.parametrize("ends_first", ["the job", "the reading"])
def test_a_job_changing_a_folder_during_a_full_reading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ends_first: str
) -> None:
    settings = _settings(tmp_path)
    _photo(settings.darkroom)
    core = _set_up(tmp_path, settings)
    core.darkroom.tree()
    agreed = core.preview(Tidy(CAMERA)).fingerprint
    reached, may_end = threading.Event(), threading.Event()
    read = Overview.folder

    def held(overview, path):
        tree = read(overview, path)
        if not path.parts and not reached.is_set():
            reached.set()
            assert may_end.wait(10)
        return tree

    monkeypatch.setattr(Overview, "folder", held)
    found: list[FolderView] = []
    reading = threading.Thread(target=lambda: found.append(core.darkroom.read()))
    update_may_start, update_reached = threading.Event(), threading.Event()
    update = core.darkroom.update

    def update_when_told(changed):
        update_reached.set()
        assert update_may_start.wait(10)
        update(changed)

    monkeypatch.setattr(core.darkroom, "update", update_when_told)
    reading.start()
    assert reached.wait(10)  # the reading has seen the photo where it was

    job = core.start_job(Tidy(CAMERA), agreed)
    assert update_reached.wait(10)  # moved, and not yet told
    if ends_first == "the job":
        update_may_start.set()
        _end(core, job.id)
        may_end.set()
        reading.join(10)
        assert found[0].untidy_total == 0
    else:
        may_end.set()
        reading.join(10)
        update_may_start.set()
        _end(core, job.id)

    assert core.darkroom.tree().untidy_total == 0


def test_a_darkroom_that_goes_missing_and_comes_back(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    _photo(settings.darkroom)
    core = _set_up(tmp_path, settings)
    away = tmp_path / "away"

    settings.darkroom.rename(away)
    unread = _open(tmp_path)
    for _ in range(2):
        with pytest.raises(NotReady):
            unread.darkroom.tree()
    away.rename(settings.darkroom)
    known = unread.darkroom.tree()
    assert _photos(known) == 1

    # Once in use, it is the reading that says the folder is not there.
    settings.darkroom.rename(away)
    assert unread.darkroom.tree() == known
    with pytest.raises(NoSuchFolder):
        unread.darkroom.read()
    away.rename(settings.darkroom)
    assert unread.darkroom.read() == known
    assert core.darkroom.tree() == known


def test_closing_during_a_reading_and_a_job(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _settings(tmp_path)
    _photo(settings.darkroom)
    _photo(settings.darkroom, "b.jpg")
    core = _set_up(tmp_path, settings)
    agreed = core.preview(Tidy(CAMERA)).fingerprint
    reading_reached, reading_may_end = threading.Event(), threading.Event()
    moving, may_move = threading.Event(), threading.Event()
    read, move = Overview.folder, builtin_transfer._make

    def held_reading(overview, path):
        if not path.parts and not reading_reached.is_set():
            reading_reached.set()
            assert reading_may_end.wait(10)
        return read(overview, path)

    def held_move(*args):
        moving.set()
        assert may_move.wait(10)
        return move(*args)

    monkeypatch.setattr(Overview, "folder", held_reading)
    monkeypatch.setattr(builtin_transfer, "_make", held_move)
    found: list[FolderView] = []
    reading = threading.Thread(target=lambda: found.append(core.darkroom.tree()))
    reading.start()
    assert reading_reached.wait(10)
    job = core.start_job(Tidy(CAMERA), agreed)
    assert moving.wait(10)

    closing = threading.Thread(target=core.close)
    closing.start()
    while not core.jobs.closed:
        closing.join(0.005)
    may_move.set()
    closing.join(10)

    assert not closing.is_alive()  # it does not wait for the reading
    ended = core.jobs.get(job.id)
    assert ended is not None and ended.outcome is JobOutcome.STOPPED
    reading_may_end.set()
    reading.join(10)
    assert found[0].untidy_total == 1
    assert core.darkroom.read() == found[0]
    with pytest.raises(JobsClosed):
        _start(core, Tidy(CAMERA))


# ---------------------------------------------------------------------------
# Changes and what is set
# ---------------------------------------------------------------------------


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
    core = _set_up(tmp_path, settings)
    assert type(core.preview(change)) is preview


def test_actions_and_opening_follow_whether_commands_are_set(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    (settings.darkroom / CAMERA).mkdir(parents=True)
    core = _set_up(tmp_path, settings)
    camera = core.darkroom.tree(CAMERA)
    off = {a.value for a in core.darkroom.actions()(camera)}
    assert not off & {"cull", "edit"}
    assert not core.opening.culling_enabled

    core.settings.store(
        replace(
            settings,
            cull_command=CommandTemplate("cull {folder}"),
            edit_command=CommandTemplate("edit {folder}"),
        )
    )

    on = {a.value for a in core.darkroom.actions()(camera)}
    assert on - off == {"cull", "edit"}
    assert core.opening.culling_enabled and core.opening.editing_enabled


def test_a_core_runs_a_use_case_on_real_folders(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    photo = _photo(settings.darkroom)
    core = _set_up(tmp_path, settings)
    preview = core.preview(Tidy(CAMERA))
    assert preview.photos == 1 and preview.needs_confirmation

    report = carry_out(core, Tidy(CAMERA))

    assert report.photos_moved == 1
    assert (photo.parent / "PHOTOS" / "a.jpg").is_file()


def test_the_settings_are_kept_in_the_given_folder(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    assert open_core(tmp_path / "config").settings.store(settings).ready
    assert open_core(tmp_path / "config").settings.current() == settings


def test_without_folders_given_the_user_s_own_are_used(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    _photo(settings.darkroom)
    assert open_core().settings.store(settings).ready
    assert (tmp_path / "config" / "config.yaml").is_file()

    carry_out(open_core(), Tidy(CAMERA))

    assert any((tmp_path / "logs" / "runs").iterdir())
    assert (tmp_path / "data").is_dir()


def test_a_plan_is_made_with_the_settings_that_hold_once_the_job_has_its_turn(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    one, two = _two_darkrooms(tmp_path)
    core = _set_up(tmp_path, one)
    agreed = core.preview(Tidy(CAMERA)).fingerprint
    roots: list[Path] = []
    plan = TidyRecipe.plan
    start = core.jobs.start

    def edited_once_started(*args):
        _edit_by_hand(tmp_path, two)
        return start(*args)

    def watched(recipe, path):
        roots.append(recipe.darkroom.root)
        return plan(recipe, path)

    monkeypatch.setattr(core.jobs, "start", edited_once_started)
    monkeypatch.setattr(TidyRecipe, "plan", watched)

    job = _end(core, core.start_job(Tidy(CAMERA), agreed).id)

    assert roots[0] == two.darkroom
    assert isinstance(job.error, PlanChanged)
