"""The list of requests, and which core call each one makes.

Core values go out as JSON as they are, so a renamed field in the core
changes the page's types (generated from ``describe_api``). The one thing
added: each folder carries the actions the core allows on it, because the
page asks and never guesses, and its name, so the page takes no path apart.

A request that opens something names a folder by its darkroom path (its
id), in the request's body, never as a full path; for a file of a publish
clash, the batch and the file's name.

Each changing action has a request to preview it and one to start it, and its
own shape of followed run, so that the page's types tell the reports apart by
``action``.

Starting and renaming a batch are one step each: their requests answer when it
is done and the changed folders have been read again. They take a date and a
title as typed, and the core says which is wrong; a blank title removes the
title of a batch that is renamed.

A run is started by a request that answers once the core has accepted it:
the job is no longer checking, and not refused. From then on ``/api/run`` says
how it is, and ``/api/run/events`` sends the same as server-sent events: the
present state first, then each change, at most ten times a second, until the
server stops. Dismissing only makes the server stop showing it.

What follows a job that changed things is done here, before it is said to have
ended: the changed folders are read again, and the core is renewed when devices
joined the settings.

Settings are read, checked and saved through the core's ``SettingUp``; the
showroom and archive are looked at on request, on a thread of their own, as
the folder dialog is. Saving replaces the core, so the next request reads
with the new settings; it shares a gate with everything that starts a job,
so a save and a run never both go ahead.

Promises: nothing is decided here. A ``Refusal`` from any request becomes a
409 with its kind (the refusal's class name) and message, and an
``AppFailed`` (the core tried, and a program did not work) a 502 with what
failed, each in one place. A path that is not a darkroom path is a 422,
before the core is asked. A folder that the system would not create or rename
is a 409 of the kind ``FolderNotChanged``. Every request under ``/api`` goes
through ``Access``. A settings file that cannot be written is the
refusal ``SettingsNotWritten``, also when saving.

May import: ``photo_darkroom_manager.core`` (the front door only), FastAPI,
pydantic.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import TypeAdapter

from photo_darkroom_manager.core import (
    Action,
    AddDevices,
    AppFailed,
    Archive,
    ArchivePreview,
    ArchiveReport,
    AreaLook,
    BatchDate,
    BatchWhereabouts,
    Change,
    DarkroomPath,
    Fingerprint,
    FolderView,
    InvalidName,
    Job,
    JobOutcome,
    JobsClosed,
    KnownDevices,
    NameChange,
    NamePart,
    NewBatch,
    NewBatchPreview,
    OnClash,
    Phase,
    Publish,
    PublishPreview,
    PublishReport,
    Refusal,
    Rename,
    SettingsHaveProblems,
    SettingsNotWritten,
    SettingTexts,
    SetupState,
    TextsChecked,
    Tidy,
    TidyPreview,
    TidyReport,
    darkroom_path,
    folder_from_text,
    title_of,
)
from photo_darkroom_manager.server.access import Access
from photo_darkroom_manager.server.closing import Closing, ClosingState
from photo_darkroom_manager.server.current_core import CurrentCore
from photo_darkroom_manager.server.current_tree import CurrentTree
from photo_darkroom_manager.server.folder_chooser import FolderChooser
from photo_darkroom_manager.server.followed_run import FollowedRun
from photo_darkroom_manager.server.threads import in_a_thread_of_its_own

__all__ = ["create_api", "describe_api"]


@dataclass(frozen=True, kw_only=True)
class FolderWithActions(FolderView):
    """The core's ``FolderView``, plus its name, what to call it where it
    stands alone, and what can be done to it."""

    # Shadows the core's property, which would not be sent as a field.
    name: str = ""
    title: str = ""
    actions: frozenset[Action]
    children: tuple[FolderWithActions, ...] = ()


@dataclass(frozen=True)
class RefusalReply:
    """The core said no: which refusal, and why.

    ``part`` says which part of a batch's name is wrong, for ``InvalidName``.
    """

    kind: str
    message: str
    part: NamePart | None = None


@dataclass(frozen=True)
class AppFailedReply:
    """A program could not be started, or exited with an error at once.

    ``program`` and ``exit_code`` are missing when no program got that far.
    """

    message: str
    detail: str | None
    program: str | None
    exit_code: int | None


@dataclass(frozen=True)
class FolderRequest:
    """Which folder of the darkroom a request is about: its id."""

    path: str


@dataclass(frozen=True)
class FolderReply:
    """The folder that was handed to a program, spelled as on disk."""

    path: DarkroomPath


@dataclass(frozen=True)
class RunGoingOnReply:
    """A changing run under way: ours, another window's or the CLI's."""

    action: str
    since: datetime


# The choices the page may send for each run. The core has one enum for them all
# and refuses what a change does not take; these keep the page's types exact.


class StopOrSkip(Enum):
    """The user's answer to clashes when nothing may be replaced."""

    STOP = "stop"
    SKIP = "skip"


class StopSkipOrReplace(Enum):
    """The user's answer to clashes when replacing is allowed (publish)."""

    STOP = "stop"
    SKIP = "skip"
    REPLACE = "replace"


@dataclass(frozen=True)
class TidyStartRequest:
    """Start the tidy that was previewed, and agreed to."""

    path: str
    fingerprint: str
    choice: StopOrSkip


@dataclass(frozen=True)
class PublishStartRequest:
    """Start the publish that was previewed, and agreed to."""

    path: str
    fingerprint: str
    choice: StopSkipOrReplace


@dataclass(frozen=True)
class ArchiveStartRequest:
    """Start the archiving that was previewed, and agreed to."""

    path: str
    fingerprint: str
    choice: StopOrSkip


@dataclass(frozen=True)
class ClashFileRequest:
    """One side of a publish clash: the batch's id and the file's name."""

    path: str
    name: str


@dataclass(frozen=True)
class NewBatchRequest:
    """A batch to start, or to add devices to: what was typed."""

    devices: list[str]
    date: str
    title: str


@dataclass(frozen=True)
class NewBatchCreateRequest(NewBatchRequest):
    """Start the batch that was previewed, and agreed to."""

    fingerprint: str


@dataclass(frozen=True)
class AddDevicesRequest:
    """Devices to add to the batch at *path*."""

    path: str
    devices: list[str]


@dataclass(frozen=True)
class AddDevicesRunRequest(AddDevicesRequest):
    """Add the devices that were previewed, and agreed to."""

    fingerprint: str


@dataclass(frozen=True)
class NewBatchPreviewReply:
    """Where the batch would be or is, and which devices it would get.

    See the core's ``NewBatchPreview``.
    """

    path: DarkroomPath
    new_batch: bool
    devices: tuple[str, ...]
    adds: tuple[str, ...]
    new_devices: tuple[str, ...]
    joins_settings: tuple[str, ...]
    fingerprint: Fingerprint


@dataclass(frozen=True)
class NewBatchReply:
    """The batch that was created, or got devices."""

    path: DarkroomPath
    new_batch: bool
    added: tuple[str, ...]


@dataclass(frozen=True)
class RenameRequest:
    """A batch and the date and title typed for it; ``None`` keeps them."""

    path: str
    date: str | None = None
    title: str | None = None


@dataclass(frozen=True)
class RenameRunRequest(RenameRequest):
    """Do the rename that was previewed, and agreed to."""

    fingerprint: str = ""


@dataclass(frozen=True)
class RenamePreviewReply:
    """The rename asked for, and the batch's name as it reads now."""

    path: DarkroomPath
    new_path: DarkroomPath
    devices: tuple[str, ...]
    date: str
    title: str | None
    unchanged: bool
    fingerprint: Fingerprint


@dataclass(frozen=True)
class RenameReply:
    """The batch before and after."""

    path: DarkroomPath
    new_path: DarkroomPath


@dataclass(frozen=True)
class SettingsFormReply:
    """The settings to fill a form with; see the core's ``SettingsToEdit``."""

    texts: SettingTexts
    checked: TextsChecked
    stored: bool
    file: str
    unreadable: str | None
    can_choose_folder: bool


@dataclass(frozen=True)
class LookRequest:
    """Which typed folder to look at."""

    area: Literal["showroom", "archive"]
    texts: SettingTexts


@dataclass(frozen=True)
class SaveSettingsReply:
    """Saved, or the problems that stopped it.

    Args:
        warnings: What is still worth a look.
        darkroom_changed: The tree shown is of another darkroom, or of none.
        kept_copy: Where the old file was copied, when it could not be read.
    """

    saved: bool
    problems: dict[str, str]
    warnings: dict[str, str]
    darkroom_changed: bool = False
    kept_copy: str | None = None


@dataclass(frozen=True)
class ChooseFolderRequest:
    """The text of the folder's field, to start the dialog there."""

    text: str


@dataclass(frozen=True)
class ChosenFolderReply:
    """The folder picked; ``None`` when none was."""

    path: str | None


@dataclass(frozen=True)
class RunRequest:
    """Which followed run a request is about."""

    id: str


@dataclass(frozen=True)
class CloseRequest:
    """The page's answer to closing the window during a run."""

    answer: Literal["keep", "stop"]


RunPhase = Literal["running", "finished", "failed"]


@dataclass(frozen=True, kw_only=True)
class _FollowedRunReply:
    """The run started from here, as it is now, whatever it does.

    ``current`` is the name of the file being moved. A report comes with
    ``finished``, ``error`` with ``failed``: the run ended with an error and
    has no report.
    """

    id: str
    path: DarkroomPath
    name: str
    phase: RunPhase
    done: int
    total: int
    current: str | None
    stopping: bool
    error: str | None


@dataclass(frozen=True, kw_only=True)
class TidyRunReply(_FollowedRunReply):
    action: Literal["tidy"]
    report: TidyReport | None


@dataclass(frozen=True, kw_only=True)
class PublishRunReply(_FollowedRunReply):
    action: Literal["publish"]
    report: PublishReport | None


@dataclass(frozen=True, kw_only=True)
class ArchiveRunReply(_FollowedRunReply):
    action: Literal["archive"]
    report: ArchiveReport | None


RunReply = TidyRunReply | PublishRunReply | ArchiveRunReply

_RUN_REPLIES: dict[str, type[RunReply]] = {
    "tidy": TidyRunReply,
    "publish": PublishRunReply,
    "archive": ArchiveRunReply,
}


@dataclass(frozen=True)
class RunState:
    """What there is to say about runs and closing; also each event."""

    run: RunReply | None
    closing: ClosingState


_EVENT = TypeAdapter(RunState)
_EVENT_EVERY_S = 0.1
_QUIET_EVENTS_UNTIL_COMMENT = 150
"""A comment every 15 s, so that a page that is gone is noticed."""

_REPLIES: dict[int | str, dict[str, Any]] = {
    409: {"model": RefusalReply},
    502: {"model": AppFailedReply},
}


def create_api(
    current_core: CurrentCore,
    followed: FollowedRun,
    closing: Closing,
    access: Access,
    page: Path,
    folders: FolderChooser,
) -> FastAPI:
    """The app uvicorn serves: the requests, and the built page at *page*."""
    tree = CurrentTree(current_core)
    jobs = current_core.jobs

    def after_change(job: Job) -> None:
        """Runs on the job's thread, before the job is said to have ended."""
        if job.report is None:  # it broke off: what it changed is unknown
            if isinstance(job.change, NewBatch | AddDevices):
                current_core.renew()  # new devices may be stored already
            tree.forget()
        elif getattr(job.report, "joins_settings", ()):
            current_core.renew()
            tree.forget()  # the next core reads it all: not now too
        else:
            tree.update(job.changed)

    current_core.after_change = after_change
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    api.middleware("http")(access.guard)

    @api.exception_handler(Refusal)
    def reply_refusal(request: Request, refusal: Refusal) -> JSONResponse:
        part = refusal.part if isinstance(refusal, InvalidName) else None
        reply = RefusalReply(type(refusal).__name__, str(refusal), part)
        return JSONResponse(asdict(reply), status_code=409)

    @api.exception_handler(_FolderNotChanged)
    def reply_folder_not_changed(
        request: Request, failure: _FolderNotChanged
    ) -> JSONResponse:
        reply = RefusalReply("FolderNotChanged", str(failure))
        return JSONResponse(asdict(reply), status_code=409)

    @api.exception_handler(AppFailed)
    def reply_app_failed(request: Request, failure: AppFailed) -> JSONResponse:
        program = failure.command[0] if failure.command else None
        reply = AppFailedReply(
            failure.message, failure.detail, program, failure.exit_code
        )
        return JSONResponse(asdict(reply), status_code=502)

    @api.get("/api/setup")
    def read_setup() -> SetupState:
        return current_core.setup_state()

    def shown(folder: FolderView) -> FolderWithActions:
        return _with_actions(folder, current_core.core().overview.actions)

    @api.get("/api/darkroom", responses={409: {"model": RefusalReply}})
    def read_darkroom() -> FolderWithActions:
        """Everything, read again."""
        return shown(tree.read())

    @api.get("/api/darkroom/kept", responses={409: {"model": RefusalReply}})
    def read_kept_darkroom() -> FolderWithActions:
        """The tree as last read, with what runs changed read again."""
        return shown(tree.kept())

    @api.get("/api/run-going-on", responses={409: {"model": RefusalReply}})
    def read_run_going_on() -> RunGoingOnReply | None:
        going_on = jobs.going_on()
        if going_on is None:
            return None
        return RunGoingOnReply(going_on.action, going_on.since)

    @api.post("/api/tidy/preview", responses={409: {"model": RefusalReply}})
    def preview_tidy(request: FolderRequest) -> TidyPreview:
        change = Tidy(_folder_id(request.path))
        return current_core.core().preview(change)

    @api.post("/api/tidy/start", responses={409: {"model": RefusalReply}})
    def start_tidy(request: TidyStartRequest) -> RunState:
        change = Tidy(_folder_id(request.path))
        return start(change, request.fingerprint, request.choice)

    @api.post("/api/publish/preview", responses={409: {"model": RefusalReply}})
    def preview_publish(request: FolderRequest) -> PublishPreview:
        change = Publish(_folder_id(request.path))
        return current_core.core().preview(change)

    @api.post("/api/publish/start", responses={409: {"model": RefusalReply}})
    def start_publish(request: PublishStartRequest) -> RunState:
        change = Publish(_folder_id(request.path))
        return start(change, request.fingerprint, request.choice)

    @api.post("/api/archive/preview", responses={409: {"model": RefusalReply}})
    def preview_archive(request: FolderRequest) -> ArchivePreview:
        change = Archive(_folder_id(request.path))
        return current_core.core().preview(change)

    @api.post("/api/archive/start", responses={409: {"model": RefusalReply}})
    def start_archive(request: ArchiveStartRequest) -> RunState:
        change = Archive(_folder_id(request.path))
        return start(change, request.fingerprint, request.choice)

    @api.get("/api/new-batch/devices", responses={409: {"model": RefusalReply}})
    def read_known_devices() -> KnownDevices:
        return current_core.core().known_devices()

    @api.post("/api/new-batch/preview", responses={409: {"model": RefusalReply}})
    def preview_new_batch(request: NewBatchRequest) -> NewBatchPreviewReply:
        change = _new_batch(request)
        return _new_batch_preview(current_core.core().preview(change))

    @api.post("/api/new-batch/create", responses={409: {"model": RefusalReply}})
    def create_batch(request: NewBatchCreateRequest) -> NewBatchReply:
        report = at_once(_new_batch(request), request.fingerprint)
        return NewBatchReply(report.path, report.new_batch, report.added)

    @api.post("/api/add-devices/preview", responses={409: {"model": RefusalReply}})
    def preview_add_devices(request: AddDevicesRequest) -> NewBatchPreviewReply:
        change = AddDevices(_folder_id(request.path), tuple(request.devices))
        return _new_batch_preview(current_core.core().preview(change))

    @api.post("/api/add-devices/run", responses={409: {"model": RefusalReply}})
    def add_devices(request: AddDevicesRunRequest) -> NewBatchReply:
        change = AddDevices(_folder_id(request.path), tuple(request.devices))
        report = at_once(change, request.fingerprint)
        return NewBatchReply(report.path, report.new_batch, report.added)

    @api.post("/api/rename/preview", responses={409: {"model": RefusalReply}})
    def preview_rename(request: RenameRequest) -> RenamePreviewReply:
        change = Rename(_folder_id(request.path), _name_change(request))
        preview = current_core.core().preview(change)
        batch = preview.batch
        return RenamePreviewReply(
            preview.path,
            preview.new_path,
            preview.devices,
            str(batch.date),
            batch.title,
            preview.unchanged,
            preview.fingerprint,
        )

    @api.post("/api/rename/run", responses={409: {"model": RefusalReply}})
    def rename_batch(request: RenameRunRequest) -> RenameReply:
        change = Rename(_folder_id(request.path), _name_change(request))
        report = at_once(change, request.fingerprint)
        return RenameReply(report.path, report.new_path)

    def start_job(
        change: Change, fingerprint: str, on_clash: OnClash = OnClash.STOP
    ) -> Job:
        """Called holding ``current_core.changing``, so that the settings the
        job works with cannot be saved over before it has its turn."""
        followed.job()  # seen before the core may forget it
        core = current_core.core()
        try:
            return core.start_job(change, Fingerprint(fingerprint), on_clash)
        except JobsClosed:
            raise _closing_down() from None

    def start(
        change: Change, fingerprint: str, choice: StopOrSkip | StopSkipOrReplace
    ) -> RunState:
        """Start a run, and answer once it is accepted."""
        # Held until it is followed, so that a later start cannot come first.
        with current_core.changing:
            job = start_job(change, fingerprint, OnClash(choice.value))
            job = jobs.wait(job.id, until=Phase.WORKING)
            if job.outcome is JobOutcome.REFUSED:
                assert job.error is not None
                raise job.error
            followed.follow(job)
        return run_state()

    def at_once(change: Change, fingerprint: str) -> Any:
        """Carry out a change of one step, and answer with its report."""
        with current_core.changing:  # held to the end: a save waits for it
            job = jobs.wait(start_job(change, fingerprint).id)
        if isinstance(job.error, OSError):
            raise _FolderNotChanged(job.error.strerror or str(job.error))
        if job.error is not None:
            raise job.error
        if job.report is None:  # stopped before it began
            raise _closing_down()
        return job.report

    def run_state() -> RunState:
        job = followed.job()
        return RunState(_run_reply(job) if job else None, closing.state)

    @api.get("/api/run")
    def read_run() -> RunState:
        return run_state()

    @api.get("/api/run/events", include_in_schema=False)
    async def follow_run() -> StreamingResponse:
        async def events() -> AsyncIterator[bytes]:
            sent, quiet = b"", 0
            while not jobs.closed:
                state = _EVENT.dump_json(run_state())
                if state != sent:
                    sent, quiet = state, 0
                    yield b"data: " + state + b"\n\n"
                elif (quiet := quiet + 1) >= _QUIET_EVENTS_UNTIL_COMMENT:
                    quiet = 0
                    yield b": still here\n\n"
                await asyncio.sleep(_EVENT_EVERY_S)

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store"},
        )

    @api.post("/api/run/stop")
    def stop_run(request: RunRequest) -> RunState:
        followed.stop(request.id)
        return run_state()

    @api.post("/api/run/dismiss")
    def dismiss_run(request: RunRequest) -> RunState:
        followed.dismiss(request.id)
        return run_state()

    @api.post("/api/close")
    def answer_closing(request: CloseRequest) -> RunState:
        if request.answer == "keep":
            closing.keep_running()
        else:
            closing.stop_and_close()
        return run_state()

    @api.get("/api/whereabouts", responses={409: {"model": RefusalReply}})
    async def read_whereabouts() -> tuple[BatchWhereabouts, ...]:
        return await waiting(lambda: current_core.core().whereabouts.of_batches())

    async def waiting[T](work: Callable[[], T]) -> T:
        return await in_a_thread_of_its_own(work, lambda: jobs.closed)

    @api.get("/api/settings")
    async def read_settings() -> SettingsFormReply:
        form = await waiting(current_core.setup.to_edit)
        return SettingsFormReply(
            form.texts,
            form.checked,
            form.stored,
            str(form.file),
            form.unreadable,
            folders.can_ask,
        )

    @api.post("/api/settings/check")
    async def check_settings(texts: SettingTexts) -> TextsChecked:
        return await waiting(lambda: current_core.setup.check_texts(texts))

    @api.post("/api/settings/look")
    async def look_at_area(request: LookRequest) -> AreaLook:
        return await waiting(
            lambda: current_core.setup.look(request.area, request.texts)
        )

    @api.post("/api/settings/save", responses={409: {"model": RefusalReply}})
    async def save_settings(texts: SettingTexts) -> SaveSettingsReply:
        return await waiting(lambda: _save(texts))

    def _save(texts: SettingTexts) -> SaveSettingsReply:
        with current_core.changing:
            try:
                saved = current_core.setup.save_texts(texts)
            except SettingsHaveProblems as refused:
                checked = refused.checked
                return SaveSettingsReply(False, checked.problems, checked.warnings)
            except OSError as error:
                raise SettingsNotWritten(error.strerror or str(error)) from error
            darkroom_changed = current_core.renew(saved.settings.darkroom)
        if darkroom_changed:
            followed.forget_ended()
        kept = str(saved.kept_copy) if saved.kept_copy else None
        return SaveSettingsReply(True, {}, saved.warnings, darkroom_changed, kept)

    @api.post("/api/settings/choose-folder")
    async def choose_folder(request: ChooseFolderRequest) -> ChosenFolderReply:
        def ask() -> str | None:
            try:
                start = folder_from_text(request.text)
            except ValueError:
                start = None
            return folders.choose(start)

        return ChosenFolderReply(await waiting(ask))

    @api.post("/api/open", responses=_REPLIES)
    def open_folder(request: FolderRequest) -> FolderReply:
        path = _folder_id(request.path)
        return FolderReply(current_core.core().opening.in_file_manager(path))

    @api.post("/api/cull", responses=_REPLIES)
    def cull_folder(request: FolderRequest) -> FolderReply:
        path = _folder_id(request.path)
        return FolderReply(current_core.core().opening.for_culling(path))

    @api.post("/api/edit", responses=_REPLIES)
    def edit_folder(request: FolderRequest) -> FolderReply:
        path = _folder_id(request.path)
        return FolderReply(current_core.core().opening.for_editing(path))

    @api.post("/api/open-album", responses=_REPLIES)
    def open_album(request: FolderRequest) -> FolderReply:
        path = _folder_id(request.path)
        return FolderReply(current_core.core().opening.album_in_file_manager(path))

    @api.post("/api/open-publish-file", responses=_REPLIES)
    def open_publish_file(request: ClashFileRequest) -> FolderReply:
        path = _folder_id(request.path)
        opening = current_core.core().opening
        return FolderReply(opening.file_to_publish(path, request.name))

    @api.post("/api/open-album-file", responses=_REPLIES)
    def open_album_file(request: ClashFileRequest) -> FolderReply:
        path = _folder_id(request.path)
        opening = current_core.core().opening
        return FolderReply(opening.file_in_album(path, request.name))

    @api.post("/api/open-archive-folder", responses=_REPLIES)
    def open_archive_folder(request: FolderRequest) -> FolderReply:
        path = _folder_id(request.path)
        opening = current_core.core().opening
        return FolderReply(opening.archive_folder_in_file_manager(path))

    _serve_page(api, page)
    return api


class _FolderNotChanged(Exception):
    """The system would not create or rename a folder; the message is its."""


def _new_batch_preview(preview: NewBatchPreview) -> NewBatchPreviewReply:
    return NewBatchPreviewReply(
        preview.path,
        preview.new_batch,
        preview.devices,
        preview.adds,
        preview.new_devices,
        preview.joins_settings,
        preview.fingerprint,
    )


def _closing_down() -> HTTPException:
    return HTTPException(503, "the app is closing")


def _new_batch(request: NewBatchRequest) -> NewBatch:
    """The batch typed, as the core asks for it."""
    date = BatchDate.parse(request.date)
    return NewBatch(tuple(request.devices), date, request.title)


def _name_change(request: RenameRequest) -> NameChange:
    """What was typed, as the core asks for it."""
    date = None if request.date is None else BatchDate.parse(request.date)
    return NameChange(date, request.title)


def _folder_id(text: str) -> DarkroomPath:
    try:
        return darkroom_path(text)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None


def describe_api() -> dict[str, Any]:
    """The OpenAPI description the page's types are generated from."""
    # Describing calls no request, so nothing is read and the page is not needed.
    current_core = CurrentCore()
    run = FollowedRun(current_core.jobs)
    api = create_api(current_core, run, Closing(run), Access(), Path(), FolderChooser())
    description = api.openapi()
    # Replies are always sent whole, but a field with a default is described
    # as optional, which would hide a renamed field from the page's check.
    for schema in description["components"]["schemas"].values():
        if "properties" in schema:
            schema["required"] = list(schema["properties"])
    return description


def _run_reply(job: Job) -> RunReply:
    change = job.change
    assert isinstance(change, Tidy | Publish | Archive)  # only these are followed
    phase: RunPhase = "running"
    if job.phase is Phase.ENDED:
        phase = "finished" if job.error is None else "failed"
    error = None
    if job.error is not None:
        error = str(job.error) or type(job.error).__name__
    values: dict[str, Any] = {
        "id": job.id,
        "action": change.kind,
        "path": change.path,
        "name": title_of(change.path),
        "phase": phase,
        "done": job.done,
        "total": job.total,
        "current": job.current.name if job.current else None,
        "stopping": job.stopping,
        "report": job.report,
        "error": error,
    }
    return _RUN_REPLIES[change.kind](**values)


def _with_actions(
    folder: FolderView, actions_of: Callable[[FolderView], frozenset[Action]]
) -> FolderWithActions:
    values = {f.name: getattr(folder, f.name) for f in fields(folder)}
    values["children"] = tuple(
        _with_actions(child, actions_of) for child in folder.children
    )
    return FolderWithActions(
        **values,
        name=folder.name,
        title=title_of(folder.path),
        actions=actions_of(folder),
    )


def _serve_page(api: FastAPI, page: Path) -> None:
    if (page / "index.html").is_file():
        api.mount("/", StaticFiles(directory=page, html=True), name="page")
        return

    @api.get("/", include_in_schema=False)
    def say_page_is_missing() -> PlainTextResponse:
        return PlainTextResponse(
            "The page is not built. Run: npm run build "
            "(in src/photo_darkroom_manager/gui/page)",
            status_code=503,
        )
