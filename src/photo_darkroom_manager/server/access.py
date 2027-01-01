"""Who may talk to the server: this computer, holding the secret key.

A new key is made at each start. The window opens ``/?key=...`` once; the
server answers with the key in an HttpOnly, SameSite=Strict cookie and a
redirect to the plain address, so the key does not stay in the page.

Promises: a request is refused unless its ``Host`` is ``127.0.0.1``, so a
name that resolves to this computer (DNS rebinding) gets nothing; unless its
``Origin``, when it has one, is the server itself; and, under ``/api``,
unless it carries this start's key. The cookie is named after the port,
because browsers keep cookies by host alone and two servers may run at once.

May import: Starlette.
"""

from __future__ import annotations

import secrets
from collections.abc import Awaitable, Callable

from starlette.requests import Request
from starlette.responses import PlainTextResponse, RedirectResponse, Response

__all__ = ["HOST", "Access"]

HOST = "127.0.0.1"
"""The only address the server listens on and answers to."""

_KEY_PARAMETER = "key"


class Access:
    """Guards one server start."""

    def __init__(self) -> None:
        self.key = secrets.token_urlsafe(32)

    def opening_address(self, address: str) -> str:
        """What a browser opens once to be let into the server at *address*."""
        return f"{address}/?{_KEY_PARAMETER}={self.key}"

    async def guard(
        self,
        request: Request,
        answer: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        """Refuse *request*, hand out the cookie, or let *answer* have it."""
        host = request.headers.get("host", "")
        name, _, port = host.partition(":")
        if name != HOST:
            return PlainTextResponse("unknown host", status_code=403)
        if request.headers.get("origin", f"http://{host}") != f"http://{host}":
            return PlainTextResponse("unknown origin", status_code=403)

        cookie = f"darkroom_key_{port}"
        path: str = request.scope["path"]
        offered = request.query_params.get(_KEY_PARAMETER)
        if path == "/" and offered is not None:
            if not self._is_key(offered):
                return PlainTextResponse("wrong key", status_code=403)
            redirect = RedirectResponse("/", status_code=303)
            redirect.set_cookie(cookie, self.key, httponly=True, samesite="strict")
            return redirect

        is_api = path == "/api" or path.startswith("/api/")
        if is_api and not self._is_key(request.cookies.get(cookie, "")):
            return PlainTextResponse("no key", status_code=401)
        return await answer(request)

    def _is_key(self, offered: str) -> bool:
        return secrets.compare_digest(offered.encode(), self.key.encode())
