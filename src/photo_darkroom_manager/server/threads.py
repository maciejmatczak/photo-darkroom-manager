"""Waiting for something that may take very long, on a thread of its own.

Looking at a network folder that is off blocks for most of a minute, and a
folder dialog for as long as the user likes. A thread of uvicorn's pool
would be held that long, and the program could not end.

Promises: the thread is a daemon, so it never keeps the program alive, and
the wait ends at once when the server is closing.

May import: the standard library, Starlette.
"""

from __future__ import annotations

import asyncio
import contextlib
import threading
from collections.abc import Callable

from starlette.exceptions import HTTPException

__all__ = ["in_a_thread_of_its_own"]

_LOOK_FOR_THE_END_EVERY_S = 0.1


async def in_a_thread_of_its_own[T](
    work: Callable[[], T], closing: Callable[[], bool]
) -> T:
    """What *work* returns, or raises, without holding up other requests.

    Raises:
        HTTPException: 503 when *closing* says the server is ending first.
    """
    loop = asyncio.get_running_loop()
    done: asyncio.Future[T] = loop.create_future()

    def finish(settle: Callable[[], None]) -> None:
        if not done.done():
            settle()

    def run() -> None:
        try:
            result = work()
        except Exception as error:
            failure = error
            settle = lambda: done.set_exception(failure)  # noqa: E731
        else:
            settle = lambda: done.set_result(result)  # noqa: E731
        with contextlib.suppress(RuntimeError):  # the server's loop is gone
            loop.call_soon_threadsafe(finish, settle)

    threading.Thread(target=run, name="darkroom-waiting", daemon=True).start()
    while not done.done():
        if closing():
            done.cancel()
            raise HTTPException(503, "the app is closing")
        await asyncio.wait({done}, timeout=_LOOK_FOR_THE_END_EVERY_S)
    return done.result()
