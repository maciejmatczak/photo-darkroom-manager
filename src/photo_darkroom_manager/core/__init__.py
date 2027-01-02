"""The core's front door: what a client imports, and nothing else.

A client (``cli``, ``gui``) builds the core, asks it, and gives it changes::

    setup = open_setup()
    if setup.state().ready:  # else show state().problems
        core = build_core(setup.current(), setup)
        change = Tidy(path)
        preview = core.preview(change)
        # ask the user here, if preview.needs_confirmation
        job = core.start_job(change, preview.fingerprint, OnClash.SKIP)
        job = core.jobs.wait(job.id)  # job.report, or job.error

One rule for clients: ask the user when a preview's ``needs_confirmation``
says so, unless the user said yes in advance (a ``--yes`` flag); never
decide alone that no question is needed. The change and the preview's
fingerprint are all that must cross to ``start_job``, even between two
processes (``--confirm``).

Promises: changing runs never overlap, across processes: a second one is
refused with ``RunInProgress``. Every refusal inherits ``Refusal`` and is
raised, or ends a job, before anything changes; catch it once to show any
refusal.

What is not here is not the client's: the use cases that change things, the
domain services, the plans, the ports, the adapters and the filesystem layer.
"""

from photo_darkroom_manager.core.application.archiving import (
    ArchiveBlocker,
    ArchiveClash,
    ArchivePreview,
    ArchiveReport,
)
from photo_darkroom_manager.core.application.jobs import (
    Job,
    JobOutcome,
    Jobs,
    JobsClosed,
    Phase,
)
from photo_darkroom_manager.core.application.opening import (
    NoAreaFolder,
    NoImageFound,
    NoSuchFile,
    NotConfigured,
)
from photo_darkroom_manager.core.application.publishing import (
    PublishPreview,
    PublishReport,
)
from photo_darkroom_manager.core.application.renaming import (
    RenamePreview,
    RenameReport,
)
from photo_darkroom_manager.core.application.setting_up import (
    NOT_SET_UP,
    AreaLook,
    SavedSettings,
    Setting,
    SettingsHaveProblems,
    SettingsToEdit,
    SettingUp,
    SetupState,
    TextsChecked,
)
from photo_darkroom_manager.core.application.starting_batch import (
    KnownDevices,
    NewBatchPreview,
    NewBatchReport,
    NoMainDevice,
)
from photo_darkroom_manager.core.application.tidying import (
    TidyPreview,
    TidyReport,
)
from photo_darkroom_manager.core.application.whereabouts import (
    AreaFolder,
    BatchWhereabouts,
    DeviceWhereabouts,
)
from photo_darkroom_manager.core.compose import (
    Core,
    build_core,
    open_jobs,
    open_setup,
)
from photo_darkroom_manager.core.compose.logging import (
    configure_logging,
)
from photo_darkroom_manager.core.domain.batch import (
    Batch,
    BatchDate,
    InvalidName,
    NameChange,
    NamePart,
)
from photo_darkroom_manager.core.domain.changes import (
    AddDevices,
    AnswerNotAllowed,
    Archive,
    Change,
    NewBatch,
    Publish,
    Rename,
    Tidy,
)
from photo_darkroom_manager.core.domain.command_template import (
    CommandTemplate,
    TemplateBroken,
)
from photo_darkroom_manager.core.domain.darkroom import (
    LinkedOutside,
    NameTaken,
    NoSuchFolder,
    NotABatch,
    NotADeviceFolder,
    title_of,
)
from photo_darkroom_manager.core.domain.darkroom_path import (
    DARKROOM,
    DarkroomPath,
    darkroom_path,
)
from photo_darkroom_manager.core.domain.device_names import DeviceNames
from photo_darkroom_manager.core.domain.fingerprint import (
    Fingerprint,
)
from photo_darkroom_manager.core.domain.folder_view import (
    Action,
    Counts,
    FolderKind,
    FolderView,
)
from photo_darkroom_manager.core.domain.media import (
    MediaKind,
)
from photo_darkroom_manager.core.domain.publish_recipe import (
    PublishClash,
)
from photo_darkroom_manager.core.domain.refusal import (
    Refusal,
)
from photo_darkroom_manager.core.domain.runs import (
    Failure,
    LeftAlone,
    OnClash,
    Outcome,
    PlanChanged,
    RunGoingOn,
    RunInProgress,
    StoppedOnClashes,
)
from photo_darkroom_manager.core.domain.settings import (
    AreasOverlap,
    AreaUnreachable,
    NotReady,
    Settings,
    SettingsNotWritten,
    SettingTexts,
    SettingUnavailable,
    TransferKind,
    folder_from_text,
)
from photo_darkroom_manager.core.domain.tidy_recipe import (
    TakenTarget,
    TidyClash,
)
from photo_darkroom_manager.core.filesystem.content import (
    SizeAndDate,
)
from photo_darkroom_manager.core.ports.external_apps import (
    AppFailed,
)
from photo_darkroom_manager.core.ports.settings_store import (
    SettingsUnreadable,
)

__all__ = [
    "Action",
    "AddDevices",
    "AnswerNotAllowed",
    "AppFailed",
    "Archive",
    "ArchiveBlocker",
    "ArchiveClash",
    "ArchivePreview",
    "ArchiveReport",
    "AreaFolder",
    "AreaLook",
    "AreaUnreachable",
    "AreasOverlap",
    "Batch",
    "BatchDate",
    "BatchWhereabouts",
    "Change",
    "CommandTemplate",
    "DeviceNames",
    "Core",
    "Counts",
    "DARKROOM",
    "DarkroomPath",
    "DeviceWhereabouts",
    "Failure",
    "Fingerprint",
    "FolderKind",
    "FolderView",
    "InvalidName",
    "Job",
    "JobOutcome",
    "Jobs",
    "JobsClosed",
    "LeftAlone",
    "MediaKind",
    "NOT_SET_UP",
    "NameChange",
    "NamePart",
    "NewBatch",
    "LinkedOutside",
    "NameTaken",
    "NoAreaFolder",
    "KnownDevices",
    "NewBatchPreview",
    "NewBatchReport",
    "NoImageFound",
    "NoMainDevice",
    "NoSuchFile",
    "NoSuchFolder",
    "NotABatch",
    "NotADeviceFolder",
    "NotConfigured",
    "NotReady",
    "OnClash",
    "Outcome",
    "Phase",
    "PlanChanged",
    "Publish",
    "PublishClash",
    "PublishPreview",
    "PublishReport",
    "Refusal",
    "Rename",
    "RenamePreview",
    "RenameReport",
    "RunGoingOn",
    "RunInProgress",
    "SavedSettings",
    "Setting",
    "SettingTexts",
    "SettingUnavailable",
    "SettingUp",
    "Settings",
    "SettingsHaveProblems",
    "SettingsToEdit",
    "SettingsNotWritten",
    "SettingsUnreadable",
    "SetupState",
    "SizeAndDate",
    "StoppedOnClashes",
    "TakenTarget",
    "TemplateBroken",
    "TextsChecked",
    "Tidy",
    "TidyClash",
    "TidyPreview",
    "TidyReport",
    "TransferKind",
    "build_core",
    "configure_logging",
    "darkroom_path",
    "folder_from_text",
    "open_jobs",
    "open_setup",
    "title_of",
]
