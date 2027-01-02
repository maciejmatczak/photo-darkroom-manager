"""A change as a client sends it, and what it is told about one: its preview
and its job.

Owns the JSON shapes of the six changes and their translation into the core's
values (``change_of``), and the replies the core's previews and jobs become
(``preview_reply``, ``job_reply``). Each says its ``kind``, so that the page's
types tell previews and reports apart by it. The shape of a "no"
(``ErrorReply``) is here too, as a job ends with one.

Promises: nothing is decided here. A date and a title are handed on as typed,
and the core says which is wrong. A path that is not a darkroom path is a 422,
before the core is asked. A folder that the system would not create or rename
is an error of the kind ``FolderNotChanged``.

May import: ``photo_darkroom_manager.core`` (the front door only), FastAPI,
pydantic.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Any, Literal

from fastapi import HTTPException
from pydantic import Field

from photo_darkroom_manager.core import (
    AddDevices,
    Archive,
    ArchivePreview,
    ArchiveReport,
    BatchDate,
    Change,
    DarkroomPath,
    Fingerprint,
    InvalidName,
    Job,
    JobOutcome,
    NameChange,
    NamePart,
    NewBatch,
    NewBatchPreview,
    NewBatchReport,
    Phase,
    Publish,
    PublishPreview,
    PublishReport,
    Rename,
    RenamePreview,
    RenameReport,
    Tidy,
    TidyPreview,
    TidyReport,
    darkroom_path,
    title_of,
)

__all__ = [
    "ChangeRequest",
    "ErrorReply",
    "JobReply",
    "PreviewReply",
    "change_of",
    "error_reply",
    "folder_id",
    "job_reply",
    "preview_reply",
]


@dataclass(frozen=True)
class ErrorReply:
    """Why something did not happen, or a job failed: which kind of "no" (the
    error's class name, or ``FolderNotChanged``), and its words.

    ``part`` says which part of a batch's name is wrong, for ``InvalidName``.
    """

    kind: str
    message: str
    part: NamePart | None = None


def error_reply(error: Exception) -> ErrorReply:
    part = error.part if isinstance(error, InvalidName) else None
    name = type(error).__name__
    return ErrorReply(name, str(error) or name, part)


# What a client asks for. Dates and titles are as typed.


@dataclass(frozen=True)
class TidyChange:
    kind: Literal["tidy"]
    path: str


@dataclass(frozen=True)
class PublishChange:
    kind: Literal["publish"]
    path: str


@dataclass(frozen=True)
class ArchiveChange:
    kind: Literal["archive"]
    path: str


@dataclass(frozen=True)
class RenameChange:
    """``None`` keeps the date or title; a blank title removes it."""

    kind: Literal["rename"]
    path: str
    date: str | None = None
    title: str | None = None


@dataclass(frozen=True)
class NewBatchChange:
    kind: Literal["new_batch"]
    devices: list[str]
    date: str
    title: str


@dataclass(frozen=True)
class AddDevicesChange:
    kind: Literal["add_devices"]
    path: str
    devices: list[str]


type ChangeRequest = Annotated[
    TidyChange
    | PublishChange
    | ArchiveChange
    | RenameChange
    | NewBatchChange
    | AddDevicesChange,
    Field(discriminator="kind"),
]


def folder_id(text: str) -> DarkroomPath:
    """The darkroom path in *text*, or a 422."""
    try:
        return darkroom_path(text)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None


def change_of(request: ChangeRequest) -> Change:
    """What *request* asks for, as the core takes it.

    Raises:
        InvalidName: A date cannot be read.
        HTTPException: 422, a path is not a darkroom path.
    """
    match request:
        case TidyChange(path=path):
            return Tidy(folder_id(path))
        case PublishChange(path=path):
            return Publish(folder_id(path))
        case ArchiveChange(path=path):
            return Archive(folder_id(path))
        case RenameChange(path=path, date=date, title=title):
            new_date = None if date is None else BatchDate.parse(date)
            return Rename(folder_id(path), NameChange(new_date, title))
        case NewBatchChange(devices=devices, date=date, title=title):
            return NewBatch(tuple(devices), BatchDate.parse(date), title)
        case AddDevicesChange(path=path, devices=devices):
            return AddDevices(folder_id(path), tuple(devices))


# What a change would do.


@dataclass(frozen=True)
class RenamePreviewData:
    """The rename asked for, and the batch's name as it reads now."""

    path: DarkroomPath
    new_path: DarkroomPath
    devices: tuple[str, ...]
    date: str
    title: str | None
    unchanged: bool
    fingerprint: Fingerprint


@dataclass(frozen=True)
class NewBatchPreviewData:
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
class TidyPreviewReply:
    kind: Literal["tidy"]
    preview: TidyPreview


@dataclass(frozen=True)
class PublishPreviewReply:
    kind: Literal["publish"]
    preview: PublishPreview


@dataclass(frozen=True)
class ArchivePreviewReply:
    kind: Literal["archive"]
    preview: ArchivePreview


@dataclass(frozen=True)
class RenamePreviewReply:
    kind: Literal["rename"]
    preview: RenamePreviewData


@dataclass(frozen=True)
class NewBatchPreviewReply:
    kind: Literal["new_batch"]
    preview: NewBatchPreviewData


@dataclass(frozen=True)
class AddDevicesPreviewReply:
    kind: Literal["add_devices"]
    preview: NewBatchPreviewData


type PreviewReply = Annotated[
    TidyPreviewReply
    | PublishPreviewReply
    | ArchivePreviewReply
    | RenamePreviewReply
    | NewBatchPreviewReply
    | AddDevicesPreviewReply,
    Field(discriminator="kind"),
]


def preview_reply(change: Change, preview: Any) -> PreviewReply:
    """The core's *preview* of *change*, as it is sent."""
    match change:
        case Tidy():
            return TidyPreviewReply("tidy", preview)
        case Publish():
            return PublishPreviewReply("publish", preview)
        case Archive():
            return ArchivePreviewReply("archive", preview)
        case Rename():
            return RenamePreviewReply("rename", _rename_preview(preview))
        case NewBatch():
            return NewBatchPreviewReply("new_batch", _new_batch_preview(preview))
        case AddDevices():
            return AddDevicesPreviewReply("add_devices", _new_batch_preview(preview))


def _rename_preview(preview: RenamePreview) -> RenamePreviewData:
    batch = preview.batch
    return RenamePreviewData(
        preview.path,
        preview.new_path,
        preview.devices,
        str(batch.date),
        batch.title,
        preview.unchanged,
        preview.fingerprint,
    )


def _new_batch_preview(preview: NewBatchPreview) -> NewBatchPreviewData:
    return NewBatchPreviewData(
        preview.path,
        preview.new_batch,
        preview.devices,
        preview.adds,
        preview.new_devices,
        preview.joins_settings,
        preview.fingerprint,
    )


# A change under way or ended.


@dataclass(frozen=True)
class RenameReportData:
    """The batch before and after."""

    path: DarkroomPath
    new_path: DarkroomPath


@dataclass(frozen=True)
class NewBatchReportData:
    """The batch that was created, or got devices."""

    path: DarkroomPath
    new_batch: bool
    added: tuple[str, ...]


@dataclass(frozen=True, kw_only=True)
class _JobReply:
    """What every job has; see the core's ``Job``.

    ``current`` is the name of the file being moved, and ``error`` why it ended
    as refused, or failed with no report. Each kind adds the ``path`` and
    ``name`` of the folder it is about, and its report.
    """

    id: str
    phase: Phase
    done: int
    total: int
    current: str | None
    stopping: bool
    outcome: JobOutcome | None
    error: ErrorReply | None


@dataclass(frozen=True, kw_only=True)
class TidyJob(_JobReply):
    kind: Literal["tidy"]
    path: DarkroomPath
    name: str
    report: TidyReport | None


@dataclass(frozen=True, kw_only=True)
class PublishJob(_JobReply):
    kind: Literal["publish"]
    path: DarkroomPath
    name: str
    report: PublishReport | None


@dataclass(frozen=True, kw_only=True)
class ArchiveJob(_JobReply):
    kind: Literal["archive"]
    path: DarkroomPath
    name: str
    report: ArchiveReport | None


@dataclass(frozen=True, kw_only=True)
class RenameJob(_JobReply):
    kind: Literal["rename"]
    path: DarkroomPath
    name: str
    report: RenameReportData | None


@dataclass(frozen=True, kw_only=True)
class NewBatchJob(_JobReply):
    """The batch is known once it is reported."""

    kind: Literal["new_batch"]
    path: DarkroomPath | None
    name: str | None
    report: NewBatchReportData | None


@dataclass(frozen=True, kw_only=True)
class AddDevicesJob(_JobReply):
    kind: Literal["add_devices"]
    path: DarkroomPath
    name: str
    report: NewBatchReportData | None


type JobReply = Annotated[
    TidyJob | PublishJob | ArchiveJob | RenameJob | NewBatchJob | AddDevicesJob,
    Field(discriminator="kind"),
]


def job_reply(job: Job) -> JobReply:
    """*job* as it is sent."""
    shared: dict[str, Any] = {
        "id": job.id,
        "phase": job.phase,
        "done": job.done,
        "total": job.total,
        "current": job.current.name if job.current else None,
        "stopping": job.stopping,
        "outcome": job.outcome,
        "error": _job_error(job),
    }

    def about(path: DarkroomPath) -> dict[str, Any]:
        return {"path": path, "name": title_of(path), **shared}

    match job.change:
        case Tidy(path=path):
            return TidyJob(kind="tidy", report=job.report, **about(path))
        case Publish(path=path):
            return PublishJob(kind="publish", report=job.report, **about(path))
        case Archive(path=path):
            return ArchiveJob(kind="archive", report=job.report, **about(path))
        case Rename(path=path):
            renamed = job.report and _rename_report(job.report)
            return RenameJob(kind="rename", report=renamed, **about(path))
        case NewBatch():
            made = job.report and _new_batch_report(job.report)
            batch = made.path if made else None
            name = title_of(batch) if batch else None
            return NewBatchJob(
                kind="new_batch", path=batch, name=name, report=made, **shared
            )
        case AddDevices(path=path):
            added = job.report and _new_batch_report(job.report)
            return AddDevicesJob(kind="add_devices", report=added, **about(path))


def _job_error(job: Job) -> ErrorReply | None:
    error = job.error
    if error is None:
        return None
    one_step = isinstance(job.change, Rename | NewBatch | AddDevices)
    if one_step and isinstance(error, OSError):
        return ErrorReply("FolderNotChanged", error.strerror or str(error))
    return error_reply(error)


def _rename_report(report: RenameReport) -> RenameReportData:
    return RenameReportData(report.path, report.new_path)


def _new_batch_report(report: NewBatchReport) -> NewBatchReportData:
    return NewBatchReportData(report.path, report.new_batch, report.added)
