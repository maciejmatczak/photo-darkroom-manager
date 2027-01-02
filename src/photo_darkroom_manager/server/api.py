"""The list of requests, and which core call each one makes.

Core values go out as JSON as they are, so a renamed field in the core
changes the page's types (generated from ``describe_api``). The one thing
added: each folder carries the actions the core allows on it, because the
page asks and never guesses, and its name, so the page takes no path apart.

A request that opens something names a folder by its darkroom path (its
id), in the request's body, never as a full path; for a file of a publish
clash, the batch and the file's name.

A change has no requests of its own: ``/api/previews`` says what it would do
and ``/api/jobs`` carries it out, answering at once with the job.
``/api/jobs/...`` says how one is and stops it, and ``/api/events`` says what
changed (``events``). What a change, a preview and a job look like is in
``changes``.

What follows a job that changed things is done here, before it is said to have
ended: the changed folders are read again, the core is renewed when devices
joined the settings, and the events are told.

Settings are read, checked and saved through the core's ``SettingUp``; the
showroom and archive are looked at on request, on a thread of their own, as
the folder dialog is. Saving replaces the core, so the next request reads
with the new settings; it shares a gate with the start of a job, so that the
settings a job starts with are not replaced before it has its turn.

Promises: nothing is decided here. A ``Refusal`` from any request becomes a
409 with its kind (the refusal's class name) and message, and an
``AppFailed`` (the core tried, and a program did not work) a 502 with what
failed, each in one place; a job that is refused says so in itself. A job that
cannot be started as the program ends is a 503. Every request under ``/api``
goes through ``Access``. A settings file that cannot be written is the
refusal ``SettingsNotWritten``, also when saving.

May import: ``photo_darkroom_manager.core`` (the front door only), FastAPI,
pydantic.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from photo_darkroom_manager.core import (
    Action,
    AddDevices,
    AppFailed,
    AreaLook,
    BatchWhereabouts,
    DarkroomPath,
    Fingerprint,
    FolderView,
    Job,
    JobsClosed,
    KnownDevices,
    NewBatch,
    OnClash,
    Refusal,
    SettingsHaveProblems,
    SettingsNotWritten,
    SettingTexts,
    SetupState,
    TextsChecked,
    folder_from_text,
    title_of,
)
from photo_darkroom_manager.server.access import Access
from photo_darkroom_manager.server.changes import (
    ChangeRequest,
    ErrorReply,
    JobReply,
    PreviewReply,
    change_of,
    error_reply,
    folder_id,
    job_reply,
    preview_reply,
)
from photo_darkroom_manager.server.closing import Closing, ClosingState
from photo_darkroom_manager.server.current_core import CurrentCore
from photo_darkroom_manager.server.current_tree import CurrentTree
from photo_darkroom_manager.server.events import EventMessage, Events
from photo_darkroom_manager.server.folder_chooser import FolderChooser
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


@dataclass(frozen=True)
class ClashFileRequest:
    """One side of a publish clash: the batch's id and the file's name."""

    path: str
    name: str


@dataclass(frozen=True)
class StartJobRequest:
    """Carry out *change*, if its plan is still the one previewed, which
    *fingerprint* says; *on_clash* is the user's answer to clashes."""

    change: ChangeRequest
    fingerprint: str
    on_clash: OnClash = OnClash.STOP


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
class CloseRequest:
    """The page's answer to closing the window during a run."""

    answer: Literal["keep", "stop"]


@dataclass(frozen=True)
class ClosingReply:
    closing: ClosingState


_REPLIES: dict[int | str, dict[str, Any]] = {
    409: {"model": ErrorReply},
    502: {"model": AppFailedReply},
}
_REFUSALS: dict[int | str, dict[str, Any]] = {409: {"model": ErrorReply}}


def create_api(
    current_core: CurrentCore,
    closing: Closing,
    access: Access,
    page: Path,
    folders: FolderChooser,
) -> FastAPI:
    """The app uvicorn serves: the requests, and the built page at *page*."""
    tree = CurrentTree(current_core)
    jobs = current_core.jobs
    events = Events(jobs, closing)

    def after_change(job: Job) -> None:
        """Runs on the job's thread, before the job is said to have ended."""
        joined = bool(getattr(job.report, "joins_settings", ()))
        # A job that broke off may have stored new devices already.
        unknown = job.report is None
        if joined or (unknown and isinstance(job.change, NewBatch | AddDevices)):
            current_core.renew()
            events.settings_changed()
        if unknown or joined:
            tree.forget()  # the next reading reads it all: not now too
        elif job.changed:
            tree.update(job.changed)
        else:
            return
        events.darkroom_changed()

    current_core.after_change = after_change
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    api.middleware("http")(access.guard)

    @api.exception_handler(Refusal)
    def reply_refusal(request: Request, refusal: Refusal) -> JSONResponse:
        return JSONResponse(asdict(error_reply(refusal)), status_code=409)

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

    @api.get("/api/darkroom", responses=_REFUSALS)
    def read_darkroom() -> FolderWithActions:
        """Everything, read again."""
        return shown(tree.read())

    @api.get("/api/darkroom/kept", responses=_REFUSALS)
    def read_kept_darkroom() -> FolderWithActions:
        """The tree as last read, with what runs changed read again."""
        return shown(tree.kept())

    @api.get("/api/run-going-on", responses=_REFUSALS)
    def read_run_going_on() -> RunGoingOnReply | None:
        going_on = jobs.going_on()
        if going_on is None:
            return None
        return RunGoingOnReply(going_on.action, going_on.since)

    @api.post("/api/previews", responses=_REFUSALS)
    def preview_change(request: ChangeRequest) -> PreviewReply:
        change = change_of(request)
        return preview_reply(change, current_core.core().preview(change))

    @api.post("/api/jobs", responses=_REFUSALS)
    def start_job(request: StartJobRequest) -> JobReply:
        change = change_of(request.change)
        agreed = Fingerprint(request.fingerprint)
        # Held so that a save cannot replace the settings before the job has
        # its turn.
        with current_core.changing:
            try:
                core = current_core.core()
                return job_reply(core.start_job(change, agreed, request.on_clash))
            except JobsClosed:
                raise HTTPException(503, "the app is closing") from None

    def reply_to(job: Job | None) -> JobReply:
        if job is None:
            raise HTTPException(404, "no such job is remembered")
        return job_reply(job)

    @api.get("/api/jobs/current")
    def read_current_job() -> JobReply | None:
        job = jobs.current()
        return job_reply(job) if job else None

    @api.get("/api/jobs/{job_id}")
    def read_job(job_id: str) -> JobReply:
        return reply_to(jobs.get(job_id))

    @api.post("/api/jobs/{job_id}/stop")
    def stop_job(job_id: str) -> JobReply:
        return reply_to(jobs.stop(job_id))

    @api.get(
        "/api/events",
        response_class=StreamingResponse,
        responses={200: {"model": EventMessage}},
    )
    async def follow_events() -> StreamingResponse:
        return StreamingResponse(
            events.stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store"},
        )

    @api.post("/api/close")
    def answer_closing(request: CloseRequest) -> ClosingReply:
        if request.answer == "keep":
            closing.keep_running()
        else:
            closing.stop_and_close()
        return ClosingReply(closing.state)

    @api.get("/api/new-batch/devices", responses=_REFUSALS)
    def read_known_devices() -> KnownDevices:
        return current_core.core().known_devices()

    @api.get("/api/whereabouts", responses=_REFUSALS)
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

    @api.post("/api/settings/save", responses=_REFUSALS)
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
        events.darkroom_changed()
        events.settings_changed()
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
        path = folder_id(request.path)
        return FolderReply(current_core.core().opening.in_file_manager(path))

    @api.post("/api/cull", responses=_REPLIES)
    def cull_folder(request: FolderRequest) -> FolderReply:
        path = folder_id(request.path)
        return FolderReply(current_core.core().opening.for_culling(path))

    @api.post("/api/edit", responses=_REPLIES)
    def edit_folder(request: FolderRequest) -> FolderReply:
        path = folder_id(request.path)
        return FolderReply(current_core.core().opening.for_editing(path))

    @api.post("/api/open-album", responses=_REPLIES)
    def open_album(request: FolderRequest) -> FolderReply:
        path = folder_id(request.path)
        return FolderReply(current_core.core().opening.album_in_file_manager(path))

    @api.post("/api/open-publish-file", responses=_REPLIES)
    def open_publish_file(request: ClashFileRequest) -> FolderReply:
        path = folder_id(request.path)
        opening = current_core.core().opening
        return FolderReply(opening.file_to_publish(path, request.name))

    @api.post("/api/open-album-file", responses=_REPLIES)
    def open_album_file(request: ClashFileRequest) -> FolderReply:
        path = folder_id(request.path)
        opening = current_core.core().opening
        return FolderReply(opening.file_in_album(path, request.name))

    @api.post("/api/open-archive-folder", responses=_REPLIES)
    def open_archive_folder(request: FolderRequest) -> FolderReply:
        path = folder_id(request.path)
        opening = current_core.core().opening
        return FolderReply(opening.archive_folder_in_file_manager(path))

    _serve_page(api, page)
    return api


def describe_api() -> dict[str, Any]:
    """The OpenAPI description the page's types are generated from."""
    # Describing calls no request, so nothing is read and the page is not needed.
    current_core = CurrentCore()
    closing = Closing(current_core.jobs)
    api = create_api(current_core, closing, Access(), Path(), FolderChooser())
    description = api.openapi()
    # Replies are always sent whole, but a field with a default is described
    # as optional, which would hide a renamed field from the page's check.
    for schema in description["components"]["schemas"].values():
        if "properties" in schema:
            schema["required"] = list(schema["properties"])
    return description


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
