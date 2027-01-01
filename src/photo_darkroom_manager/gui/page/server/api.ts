// The requests of server/api.py, typed by the types generated from it.

import type {
  AppFailedReply,
  AreaLook,
  ArchivePreview,
  ArchiveStartRequest,
  BatchWhereabouts,
  ChooseFolderRequest,
  ChosenFolderReply,
  ClashFileRequest,
  CloseRequest,
  FolderReply,
  FolderRequest,
  FolderWithActions,
  LookRequest,
  AddDevicesRequest,
  AddDevicesRunRequest,
  KnownDevices,
  NewBatchCreateRequest,
  NewBatchPreviewReply,
  NewBatchReply,
  NewBatchRequest,
  PublishPreview,
  PublishStartRequest,
  RefusalReply,
  RenamePreviewReply,
  RenameReply,
  RenameRequest,
  RenameRunRequest,
  RunGoingOnReply,
  RunRequest,
  RunState,
  SaveSettingsReply,
  SettingsFormReply,
  SettingTexts,
  SetupState,
  TextsChecked,
  TidyPreview,
  TidyStartRequest,
} from "./types";

/** The core said no, and changed nothing; the message says why. */
export class Refused extends Error {
  readonly kind: string;
  /** Which part of a batch's name is wrong, when that is why. */
  readonly part: RefusalReply["part"];

  constructor(reply: RefusalReply) {
    super(reply.message);
    this.kind = reply.kind;
    this.part = reply.part;
  }
}

/** The core tried, and a program did not work. */
export class ProgramFailed extends Error {
  readonly reply: AppFailedReply;

  constructor(reply: AppFailedReply) {
    super(reply.message);
    this.reply = reply;
  }
}

async function ask<Reply>(address: string, init?: RequestInit): Promise<Reply> {
  const response = await fetch(address, init).catch(() => {
    throw new Error("The app did not answer.");
  });
  if (response.status === 409) {
    throw new Refused((await response.json()) as RefusalReply);
  }
  if (response.status === 502) {
    throw new ProgramFailed((await response.json()) as AppFailedReply);
  }
  if (response.status === 401) {
    throw new Error("Open this page from the address the app gave.");
  }
  if (!response.ok) {
    throw new Error(`The server answered ${response.status} to ${address}.`);
  }
  return (await response.json()) as Reply;
}

const send = <Reply>(address: string, body: object, signal?: AbortSignal) =>
  ask<Reply>(address, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });

/** Asks for something to be done with the folder whose id is *path*. */
const onFolder = (address: string) => (path: string) =>
  send<FolderReply>(address, { path } satisfies FolderRequest);

export const readSetup = () => ask<SetupState>("/api/setup");

export const readDarkroom = () => ask<FolderWithActions>("/api/darkroom");

/** The server's tree: as last read, with what runs changed read again. */
export const readKeptDarkroom = () =>
  ask<FolderWithActions>("/api/darkroom/kept");

/** Looking can take long; *signal* gives up waiting for it. */
export const readWhereabouts = (signal?: AbortSignal) =>
  ask<BatchWhereabouts[]>("/api/whereabouts", { signal });

export const readSettings = () => ask<SettingsFormReply>("/api/settings");
export const checkSettings = (texts: SettingTexts, signal: AbortSignal) =>
  send<TextsChecked>("/api/settings/check", texts, signal);
export const lookAtArea = (
  area: LookRequest["area"],
  texts: SettingTexts,
  signal: AbortSignal,
) =>
  send<AreaLook>(
    "/api/settings/look",
    { area, texts } satisfies LookRequest,
    signal,
  );
export const saveSettings = (texts: SettingTexts) =>
  send<SaveSettingsReply>("/api/settings/save", texts);
export const chooseFolder = (text: string) =>
  send<ChosenFolderReply>("/api/settings/choose-folder", {
    text,
  } satisfies ChooseFolderRequest);

export const openFolder = onFolder("/api/open");
export const cullFolder = onFolder("/api/cull");
export const editFolder = onFolder("/api/edit");
export const openAlbum = onFolder("/api/open-album");
export const openArchiveFolder = onFolder("/api/open-archive-folder");

export const readRunGoingOn = () =>
  ask<RunGoingOnReply | null>("/api/run-going-on");

export const previewTidy = (path: string) =>
  send<TidyPreview>("/api/tidy/preview", { path } satisfies FolderRequest);
export const startTidy = (request: TidyStartRequest) =>
  send<RunState>("/api/tidy/start", request);

export const previewPublish = (path: string) =>
  send<PublishPreview>("/api/publish/preview", { path } satisfies FolderRequest);
export const startPublish = (request: PublishStartRequest) =>
  send<RunState>("/api/publish/start", request);

export const previewArchive = (path: string) =>
  send<ArchivePreview>("/api/archive/preview", { path } satisfies FolderRequest);
export const startArchive = (request: ArchiveStartRequest) =>
  send<RunState>("/api/archive/start", request);

export const previewNewBatch = (request: NewBatchRequest) =>
  send<NewBatchPreviewReply>("/api/new-batch/preview", request);
export const createBatch = (request: NewBatchCreateRequest) =>
  send<NewBatchReply>("/api/new-batch/create", request);
export const readKnownDevices = () =>
  ask<KnownDevices>("/api/new-batch/devices");
export const previewAddDevices = (request: AddDevicesRequest) =>
  send<NewBatchPreviewReply>("/api/add-devices/preview", request);
export const addDevices = (request: AddDevicesRunRequest) =>
  send<NewBatchReply>("/api/add-devices/run", request);

export const previewRename = (request: RenameRequest) =>
  send<RenamePreviewReply>("/api/rename/preview", request);
export const runRename = (request: RenameRunRequest) =>
  send<RenameReply>("/api/rename/run", request);

/** Opens one side of a publish clash: the file *name* of the batch at *path*. */
const onClashFile = (address: string) => (path: string, name: string) =>
  send<FolderReply>(address, { path, name } satisfies ClashFileRequest);

export const openPublishFile = onClashFile("/api/open-publish-file");
export const openAlbumFile = onClashFile("/api/open-album-file");

export const stopRun = (id: string) =>
  send<RunState>("/api/run/stop", { id } satisfies RunRequest);
export const dismissRun = (id: string) =>
  send<RunState>("/api/run/dismiss", { id } satisfies RunRequest);
export const answerClosing = (answer: CloseRequest["answer"]) =>
  send<RunState>("/api/close", { answer } satisfies CloseRequest);

/**
 * Calls *receive* with the run's state now and at every change, reconnecting
 * by itself. Returns what ends it.
 */
export function followRun(receive: (state: RunState) => void): () => void {
  const events = new EventSource("/api/run/events");
  events.onmessage = (event) => receive(JSON.parse(event.data) as RunState);
  return () => events.close();
}
