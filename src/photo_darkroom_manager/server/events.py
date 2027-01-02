"""Telling whoever listens what changed, as server-sent events.

Owns the messages and when each is sent. A message says what changed, not what
it is now; only a job's holds the job, as progress is frequent. ``job``: a
remembered job is new or in another state. ``darkroom``: the kept tree was
updated or forgotten. ``settings``: they were saved, or devices joined them.
``closing``: the question about closing the window changed.

Promises: nothing is replayed: a listener hears what changes from when it
starts to listen, and reads the rest itself; only a closing question that is
still open is said at once, as there is nothing to read it from. Every listener
hears everything, and of each job at least how it ended. A job is told at most
ten times a second, in its latest state. ``darkroom`` and ``settings`` never
come after the end of the job that caused them. A comment is sent every 15 s of
quiet. The streams end when the server stops.

May import: ``photo_darkroom_manager.core`` (the front door only), ``changes``,
``closing``, pydantic.
"""

from __future__ import annotations

import asyncio
import threading
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter

from photo_darkroom_manager.core import Job, Jobs
from photo_darkroom_manager.server.changes import JobReply, job_reply
from photo_darkroom_manager.server.closing import Closing, ClosingState

__all__ = ["EventMessage", "Events"]


@dataclass(frozen=True)
class JobEvent:
    changed: Literal["job"]
    job: JobReply


@dataclass(frozen=True)
class DarkroomEvent:
    changed: Literal["darkroom"]


@dataclass(frozen=True)
class SettingsEvent:
    changed: Literal["settings"]


@dataclass(frozen=True)
class ClosingEvent:
    changed: Literal["closing"]
    closing: ClosingState


type EventMessage = Annotated[
    JobEvent | DarkroomEvent | SettingsEvent | ClosingEvent,
    Field(discriminator="changed"),
]

_MESSAGE: TypeAdapter[EventMessage] = TypeAdapter(EventMessage)
_LOOK_EVERY_S = 0.1
_QUIET_LOOKS_UNTIL_COMMENT = 150
"""A comment every 15 s, so that a client that is gone is noticed."""


class Events:
    """The news of one server.

    Args:
        jobs: The jobs told about; their ``close`` ends the streams.
        closing: The question about closing the window.
    """

    def __init__(self, jobs: Jobs, closing: Closing) -> None:
        self._jobs = jobs
        self._closing = closing
        self._lock = threading.Lock()
        self._darkroom = 0
        self._settings = 0

    def darkroom_changed(self) -> None:
        """Call once the kept tree was updated or forgotten."""
        with self._lock:
            self._darkroom += 1

    def settings_changed(self) -> None:
        with self._lock:
            self._settings += 1

    def stream(self) -> AsyncIterator[bytes]:
        """What changes from now on, as the lines of one event stream."""
        # Taken here, not when the first line is asked for: what changes after
        # the client saw the answer begin must not be missed.
        listener = _Listener(self)

        async def lines() -> AsyncIterator[bytes]:
            quiet = 0
            while not self._jobs.closed:
                news = listener.news()
                for message in news:
                    yield b"data: " + _MESSAGE.dump_json(message) + b"\n\n"
                quiet = 0 if news else quiet + 1
                if quiet >= _QUIET_LOOKS_UNTIL_COMMENT:
                    quiet = 0
                    yield b": still here\n\n"
                await asyncio.sleep(_LOOK_EVERY_S)

        return lines()

    def _counts(self) -> tuple[int, int]:
        with self._lock:
            return self._darkroom, self._settings


class _Listener:
    """What one client was told already."""

    def __init__(self, events: Events) -> None:
        self._events = events
        self._jobs: dict[str, Job] = {job.id: job for job in events._jobs.remembered()}
        self._darkroom, self._settings = events._counts()
        self._closing: ClosingState = "no"

    def news(self) -> list[EventMessage]:
        """What changed since the last call."""
        # Read in this order. The question is settled after its job ends, so
        # the end is read with it; a job counts the tree as changed before it
        # ends, so the count is read after the jobs.
        closing = self._events._closing.state
        jobs = self._events._jobs.remembered()
        darkroom, settings = self._events._counts()

        news: list[EventMessage] = []
        if darkroom != self._darkroom:
            news.append(DarkroomEvent("darkroom"))
        if settings != self._settings:
            news.append(SettingsEvent("settings"))
        # A job is replaced, never altered: another object is another state.
        news += [
            JobEvent("job", job_reply(job))
            for job in jobs
            if self._jobs.get(job.id) is not job
        ]
        if closing != self._closing:
            news.append(ClosingEvent("closing", closing))

        self._jobs = {job.id: job for job in jobs}
        self._darkroom, self._settings = darkroom, settings
        self._closing = closing
        return news
