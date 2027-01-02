"""The front door offers this and no more: a client opens a ``Core`` and has no
other way to the use cases."""

from types import ModuleType

import photo_darkroom_manager.core as core

OFFERED = [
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
    "Core",
    "Counts",
    "DARKROOM",
    "DarkroomPath",
    "DeviceNames",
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
    "KnownDevices",
    "LeftAlone",
    "LinkedOutside",
    "MediaKind",
    "NOT_SET_UP",
    "NameChange",
    "NamePart",
    "NameTaken",
    "NewBatch",
    "NewBatchPreview",
    "NewBatchReport",
    "NoAreaFolder",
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
    "Settings",
    "SettingsHaveProblems",
    "SettingsNotWritten",
    "SettingsToEdit",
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
    "configure_logging",
    "darkroom_path",
    "folder_from_text",
    "open_core",
    "title_of",
]


def test_the_front_door_offers_exactly_this() -> None:
    assert sorted(core.__all__) == sorted(OFFERED)


def test_nothing_else_is_there_to_import_by_name() -> None:
    public = {
        name
        for name, value in vars(core).items()
        if not name.startswith("_") and not isinstance(value, ModuleType)
    }
    assert public == set(OFFERED)


def test_the_core_has_no_other_surface(tmp_path) -> None:
    opened = core.open_core(tmp_path / "config", tmp_path / "data")
    public = {name for name in dir(opened) if not name.startswith("_")}

    assert public == {
        "close",
        "darkroom",
        "jobs",
        "known_devices",
        "opening",
        "preview",
        "settings",
        "start_job",
        "whereabouts",
    }
