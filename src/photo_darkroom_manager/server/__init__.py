"""The server between the page and the core, on this computer only.

``start_server`` listens on a free port of ``127.0.0.1`` in a thread; the
``RunningServer`` it returns says where, and stops it. ``describe_api``
gives the description the page's types are generated from.

Promises: only a holder of this start's key gets anything from ``/api``
(``access``). Stopping returns only when the thread has ended.

May import: ``photo_darkroom_manager.core`` (the front door, nothing inside
it), FastAPI, Starlette and uvicorn; never ``gui`` or ``cli``.
"""

from __future__ import annotations

import socket
import threading
import time
from pathlib import Path

import uvicorn

from photo_darkroom_manager.core import SettingUp
from photo_darkroom_manager.server.access import HOST, Access
from photo_darkroom_manager.server.api import create_api, describe_api
from photo_darkroom_manager.server.current_core import CurrentCore

__all__ = ["BUILT_PAGE", "RunningServer", "describe_api", "start_server"]

BUILT_PAGE = Path(__file__).parents[1] / "gui" / "built"
"""Where Vite puts the finished page: inside ``gui``, which owns its source."""


class RunningServer:
    """A server that answers until ``stop``; ``start_server`` makes it."""

    def __init__(
        self,
        server: uvicorn.Server,
        listening: socket.socket,
        access: Access,
    ) -> None:
        host, port = listening.getsockname()
        self.address = f"http://{host}:{port}"
        self.opening_address = access.opening_address(self.address)
        self._server = server
        self._thread = threading.Thread(
            target=server.run,
            kwargs={"sockets": [listening]},
            name="darkroom-server",
            daemon=True,
        )

    def wait_until_stopped(self) -> None:
        """Block while the server runs; Ctrl+C interrupts the waiting."""
        # A join without a timeout cannot be interrupted on Windows.
        while self._thread.is_alive():
            self._thread.join(0.2)

    def stop(self) -> None:
        """Finish the requests under way, then end the thread."""
        self._server.should_exit = True
        self._thread.join()

    def _start_and_wait_until_answering(self) -> None:
        self._thread.start()
        while not self._server.started:
            if not self._thread.is_alive():
                raise RuntimeError("the server did not start; see the log")
            time.sleep(0.01)


def start_server(
    setup: SettingUp | None = None, page: Path = BUILT_PAGE
) -> RunningServer:
    """Start a server with a new key.

    Args:
        setup: Where the settings come from; the app's own when not given.
        page: The folder of the built page.

    Returns:
        The server, already answering.
    """
    access = Access()
    api = create_api(CurrentCore(setup), access, page)
    # Bound here, so the port is known and nothing can take it in between.
    listening = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listening.bind((HOST, 0))
    server = uvicorn.Server(
        # No log_config: uvicorn's own would write to a console that a
        # windowed program does not have. Its records reach the app's log.
        uvicorn.Config(api, log_config=None, access_log=False, ws="none")
    )
    running = RunningServer(server, listening, access)
    running._start_and_wait_until_answering()
    return running
