"""Telling whoever listens what changed, as server-sent events.

Owns the messages and when each is sent. A message says what changed, not what
it is now; only a job's holds the job, as progress is frequent. ``job``: a
remembered job is new or in another state. ``darkroom`` and ``settings``: the
core's version of the known darkroom or of the stored settings grew; the
darkroom's also when a reading ends.
``closing``: the question about closing the window changed.

Promises: nothing is replayed: a listener hears what changes from when it
starts to listen, and reads the rest itself; only a closing question that is
still open is said at once, as there is nothing to read it from. Every listener
hears everything, and of each job at least how it ended. A job is told at most
ten times a second, in its latest state. ``darkroom`` and ``settings`` never
come after the end of the job that caused them; what its folders have in the
showroom and archive may be told later. A comment is sent every 15 s of
quiet. The streams end when the server stops.

May import: ``photo_darkroom_manager.core`` (the front door only), ``changes``,
``closing``, pydantic.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter

from photo_darkroom_manager.core import Core, Job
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
        core: What is told about; its ``close`` ends the streams.
        closing: The question about closing the window.
    """

    def __init__(self, core: Core, closing: Closing) -> None:
        self._core = core
        self._jobs = core.jobs
        self._closing = closing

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

    def _versions(self) -> tuple[int, int]:
        """Of the settings and of the darkroom."""
        # In this order: new settings forget the darkroom first, so who sees
        # the one sees the other.
        return self._core.settings.version, self._core.darkroom.version


class _Listener:
    """What one client was told already."""

    def __init__(self, events: Events) -> None:
        self._events = events
        self._jobs: dict[str, Job] = {job.id: job for job in events._jobs.remembered()}
        self._settings, self._darkroom = events._versions()
        self._closing: ClosingState = "no"

    def news(self) -> list[EventMessage]:
        """What changed since the last call."""
        # Read in this order. The question is settled after its job ends, so
        # the end is read with it; a job brings the versions up to date before
        # it ends, so they are read after the jobs.
        closing = self._events._closing.state
        jobs = self._events._jobs.remembered()
        settings, darkroom = self._events._versions()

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
