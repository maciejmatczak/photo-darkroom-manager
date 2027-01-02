"""The list of requests, and which core call each one makes.

Core values go out as JSON as they are, so a renamed field in the core
changes the page's types (generated from ``describe_api``). The one thing
added: each folder carries the actions the core allows on it, because the
page asks and never guesses, and its name, so the page takes no path apart.

The darkroom is asked for as the core knows it (``GET /api/darkroom/tree``),
all of it or one folder, for all devices or for one, and reading it again is a
request of its own, answered at once; one is made when the server starts. A
request that opens something names a folder by its darkroom path (its id), in
the request's body, never as a full path, says what of it, and for a file of a
publish clash the file's name.

A change has no requests of its own: ``/api/previews`` says what it would do
and ``/api/jobs`` carries it out, answering at once with the job.
``/api/jobs/...`` says how one is and stops it, and ``/api/events`` says what
changed (``events``). What a change, a preview and a job look like is in
``changes``.

All that is remembered is the core's: the server asks it each time. Looking
at a typed folder and the folder dialog have a thread of their own.

Promises: no request waits for a reading of the darkroom or for its showroom
or archive to answer. Nothing is decided here. A ``Refusal`` from any request becomes a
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
from typing import Annotated, Any, Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from photo_darkroom_manager.core import (
    DARKROOM,
    Action,
    AppFailed,
    AreaLook,
    Core,
    DarkroomPath,
    Fingerprint,
    FolderView,
    Job,
    JobsClosed,
    KnownDevices,
    OnClash,
    OpenWhat,
    Refusal,
    SettingsHaveProblems,
    SettingsNotWritten,
    SettingTexts,
    SetupState,
    TextsChecked,
    folder_from_text,
    open_core,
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
    batch: FolderWithActions | None = None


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
class TreeReply:
    """The darkroom as known; see the core's ``KnownTree``."""

    tree: FolderWithActions | None
    reading: bool
    problem: str | None
    version: int
    devices: tuple[str, ...]
    found: int
    hidden: int


@dataclass(frozen=True)
class RefreshRequest:
    """The folder to read again, with all below it; empty: everything."""

    path: str = ""


@dataclass(frozen=True)
class OpenRequest:
    """What to open of which folder; *name* is the file, for a side of a
    publish clash."""

    path: str
    what: OpenWhat
    name: str | None = None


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
class StartJobRequest:
    """Carry out *change*, if its plan is still the one previewed, which
    *fingerprint* says; *on_clash* is the user's answer to clashes."""

    change: ChangeRequest
    fingerprint: str
    on_clash: OnClash = OnClash.STOP


@dataclass(frozen=True)
class SettingsFormReply:
    """The settings to fill a form with (see the core's ``SettingsToEdit``),
    and whether the app is set up and ready, and why not (``SetupState``)."""

    texts: SettingTexts
    checked: TextsChecked
    stored: bool
    file: str
    unreadable: str | None
    can_choose_folder: bool
    setup: SetupState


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
    core: Core,
    closing: Closing,
    access: Access,
    page: Path,
    folders: FolderChooser,
) -> FastAPI:
    """The app uvicorn serves: the requests, and the built page at *page*."""
    jobs = core.jobs
    events = Events(core, closing)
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

    @api.get("/api/darkroom/tree", responses=_REFUSALS)
    def read_tree(
        path: str = "",
        device: str = "",
        depth: Annotated[int | None, Query(ge=0)] = None,
    ) -> TreeReply:
        known = core.darkroom.known(folder_id(path), device or None, depth)
        tree = known.tree
        if tree is not None:
            tree = _with_actions(tree, core.darkroom.actions())
        return TreeReply(
            tree,
            known.reading,
            known.problem,
            known.version,
            known.devices,
            known.found,
            known.hidden,
        )

    @api.post("/api/darkroom/refresh", status_code=202)
    def refresh(request: RefreshRequest) -> None:
        path = folder_id(request.path) if request.path else DARKROOM
        core.darkroom.refresh(path)

    @api.get("/api/run-going-on", responses=_REFUSALS)
    def read_run_going_on() -> RunGoingOnReply | None:
        going_on = jobs.going_on()
        if going_on is None:
            return None
        return RunGoingOnReply(going_on.action, going_on.since)

    @api.post("/api/previews", responses=_REFUSALS)
    def preview_change(request: ChangeRequest) -> PreviewReply:
        change = change_of(request)
        return preview_reply(change, core.preview(change))

    @api.post("/api/jobs", responses=_REFUSALS)
    def start_job(request: StartJobRequest) -> JobReply:
        change = change_of(request.change)
        agreed = Fingerprint(request.fingerprint)
        try:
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

    @api.get("/api/devices", responses=_REFUSALS)
    def read_known_devices() -> KnownDevices:
        return core.known_devices()

    async def waiting[T](work: Callable[[], T]) -> T:
        return await in_a_thread_of_its_own(work, lambda: jobs.closed)

    @api.get("/api/settings")
    async def read_settings() -> SettingsFormReply:
        return await waiting(_settings)

    def _settings() -> SettingsFormReply:
        form = core.settings.to_edit()
        return SettingsFormReply(
            form.texts,
            form.checked,
            form.stored,
            str(form.file),
            form.unreadable,
            folders.can_ask,
            core.settings.state(),
        )

    @api.post("/api/settings/check")
    async def check_settings(texts: SettingTexts) -> TextsChecked:
        return await waiting(lambda: core.settings.check_texts(texts))

    @api.post("/api/settings/look")
    async def look_at_area(request: LookRequest) -> AreaLook:
        return await waiting(lambda: core.settings.look(request.area, request.texts))

    @api.put("/api/settings", responses=_REFUSALS)
    async def save_settings(texts: SettingTexts) -> SaveSettingsReply:
        return await waiting(lambda: _save(texts))

    def _save(texts: SettingTexts) -> SaveSettingsReply:
        try:
            saved = core.settings.save_texts(texts)
        except SettingsHaveProblems as refused:
            checked = refused.checked
            return SaveSettingsReply(False, checked.problems, checked.warnings)
        except OSError as error:
            raise SettingsNotWritten(error.strerror or str(error)) from error
        kept = str(saved.kept_copy) if saved.kept_copy else None
        return SaveSettingsReply(True, {}, saved.warnings, saved.darkroom_changed, kept)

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
    def open_folder(request: OpenRequest) -> FolderReply:
        path = folder_id(request.path)
        try:
            return FolderReply(core.open(path, request.what, request.name))
        except ValueError as error:  # a side of a clash without its file's name
            raise HTTPException(422, str(error)) from None

    _serve_page(api, page)
    return api


def describe_api() -> dict[str, Any]:
    """The OpenAPI description the page's types are generated from."""
    # Describing calls no request, so nothing is read and the page is not needed.
    core = open_core()
    api = create_api(core, Closing(core.jobs), Access(), Path(), FolderChooser())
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
    if folder.batch is not None:
        values["batch"] = _with_actions(folder.batch, actions_of)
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
