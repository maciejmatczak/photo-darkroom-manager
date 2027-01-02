// The requests of server/api.py, typed by the types generated from it.

import type {
  AppFailedReply,
  AreaLook,
  BatchWhereabouts,
  ChangeRequest,
  ChooseFolderRequest,
  ChosenFolderReply,
  ClashFileRequest,
  ClosingEvent,
  ClosingReply,
  CloseRequest,
  ErrorReply,
  EventMessage,
  FolderReply,
  FolderRequest,
  FolderWithActions,
  JobReply,
  KnownDevices,
  LookRequest,
  PreviewReply,
  RunGoingOnReply,
  SaveSettingsReply,
  SettingsFormReply,
  SettingTexts,
  SetupState,
  StartJobRequest,
  TextsChecked,
} from "./types";

/** What changes the darkroom is asked for by its kind. */
export type Kind = ChangeRequest["kind"];
export type ChangeOf<K extends Kind> = Extract<ChangeRequest, { kind: K }>;
export type JobOf<K extends Kind> = Extract<JobReply, { kind: K }>;
export type PreviewOf<K extends Kind> = Extract<
  PreviewReply,
  { kind: K }
>["preview"];

/** The core said no, and changed nothing; the message says why. */
export class Refused extends Error {
  readonly kind: string;
  /** Which part of a batch's name is wrong, when that is why. */
  readonly part: ErrorReply["part"];

  constructor(reply: ErrorReply) {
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

/** *maybe*: a 404 is the answer `null`. */
async function ask<Reply>(
  address: string,
  init?: RequestInit,
  maybe = false,
): Promise<Reply> {
  const response = await fetch(address, init).catch(() => {
    throw new Error("The app did not answer.");
  });
  if (response.status === 404 && maybe) return null as Reply;
  if (response.status === 409) {
    throw new Refused((await response.json()) as ErrorReply);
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

/** What the change would do; nothing changes. */
export const preview = async <K extends Kind>(change: ChangeOf<K>) =>
  (await send<PreviewReply>("/api/previews", change)).preview as PreviewOf<K>;

export const startJob = (request: StartJobRequest) =>
  send<JobReply>("/api/jobs", request);
/** The job under way, else the last; `null` before any. */
export const readCurrentJob = () => ask<JobReply | null>("/api/jobs/current");
/** `null`: the server does not remember it. */
export const readJob = (id: string) =>
  ask<JobReply | null>(`/api/jobs/${id}`, undefined, true);
export const stopJob = (id: string) =>
  send<JobReply>(`/api/jobs/${id}/stop`, {});

export const readKnownDevices = () =>
  ask<KnownDevices>("/api/new-batch/devices");

/** Opens one side of a publish clash: the file *name* of the batch at *path*. */
const onClashFile = (address: string) => (path: string, name: string) =>
  send<FolderReply>(address, { path, name } satisfies ClashFileRequest);

export const openPublishFile = onClashFile("/api/open-publish-file");
export const openAlbumFile = onClashFile("/api/open-album-file");

export const answerClosing = (answer: CloseRequest["answer"]) =>
  send<ClosingReply>("/api/close", { answer } satisfies CloseRequest);

export interface EventHandlers {
  job(job: JobReply): void;
  /** The tree the server keeps has changed. */
  darkroom(): void;
  settings(): void;
  closing(state: ClosingEvent["closing"]): void;
  /** The stream is open; *again*: it was lost before, so news was missed. */
  connected(again: boolean): void;
}

/** Calls *handlers* with the news, reconnecting by itself. Returns what ends it. */
export function followEvents(handlers: EventHandlers): () => void {
  const events = new EventSource("/api/events");
  let lost = false;
  events.onopen = () => {
    handlers.connected(lost);
    lost = false;
  };
  events.onerror = () => (lost = true);
  events.onmessage = (event) => {
    const message = JSON.parse(event.data) as EventMessage;
    if (message.changed === "job") handlers.job(message.job);
    else if (message.changed === "closing") handlers.closing(message.closing);
    else handlers[message.changed]();
  };
  return () => events.close();
}
