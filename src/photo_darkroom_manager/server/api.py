"""The list of requests, and which core call each one makes.

Core values go out as JSON as they are, so a renamed field in the core
changes the page's types (generated from ``describe_api``). The one thing
added: each folder carries the actions the core allows on it, because the
page asks and never guesses, and its name, so the page takes no path apart.

Promises: nothing is decided here. A ``Refusal`` from any request becomes a
409 with its kind (the refusal's class name) and message, in one place.
Every request under ``/api`` goes through ``Access``.

May import: ``photo_darkroom_manager.core`` (the front door only), FastAPI.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from photo_darkroom_manager.core import Action, FolderView, Refusal, SetupState
from photo_darkroom_manager.server.access import Access
from photo_darkroom_manager.server.current_core import CurrentCore

__all__ = ["create_api", "describe_api"]


@dataclass(frozen=True, kw_only=True)
class FolderWithActions(FolderView):
    """The core's ``FolderView``, plus its name and what can be done to it."""

    # Shadows the core's property, which would not be sent as a field.
    name: str = ""
    actions: frozenset[Action]
    children: tuple[FolderWithActions, ...] = ()


@dataclass(frozen=True)
class RefusalReply:
    """The core said no: which refusal, and why."""

    kind: str
    message: str


def create_api(current_core: CurrentCore, access: Access, page: Path) -> FastAPI:
    """The app uvicorn serves: the requests, and the built page at *page*."""
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    api.middleware("http")(access.guard)

    @api.exception_handler(Refusal)
    def reply_refusal(request: Request, refusal: Refusal) -> JSONResponse:
        reply = RefusalReply(type(refusal).__name__, str(refusal))
        return JSONResponse(asdict(reply), status_code=409)

    @api.get("/api/setup")
    def read_setup() -> SetupState:
        return current_core.setup_state()

    @api.get("/api/darkroom", responses={409: {"model": RefusalReply}})
    def read_darkroom() -> FolderWithActions:
        overview = current_core.core().overview
        return _with_actions(overview.darkroom(), overview.actions)

    _serve_page(api, page)
    return api


def describe_api() -> dict[str, Any]:
    """The OpenAPI description the page's types are generated from."""
    # Describing calls no request, so nothing is read and the page is not needed.
    description = create_api(CurrentCore(), Access(), Path()).openapi()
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
    return FolderWithActions(**values, name=folder.name, actions=actions_of(folder))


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
