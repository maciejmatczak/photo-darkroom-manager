// The requests of server/api.py, typed by the types generated from it.

import type {
  AppFailedReply,
  AreaLook,
  ChangeRequest,
  ChooseFolderRequest,
  ChosenFolderReply,
  ClosingEvent,
  ClosingReply,
  CloseRequest,
  ErrorReply,
  EventMessage,
  FolderReply,
  JobReply,
  KnownDevices,
  LookRequest,
  OpenRequest,
  OpenWhat,
  PreviewReply,
  RefreshRequest,
  RunGoingOnReply,
  SaveSettingsReply,
  SettingsFormReply,
  SettingTexts,
  StartJobRequest,
  TextsChecked,
  TreeReply,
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

const send = <Reply>(
  address: string,
  body: object,
  signal?: AbortSignal,
  method = "POST",
) =>
  ask<Reply>(address, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });

/** Which part of the darkroom, and how it is looked at. */
export interface TreeOf {
  /** The folder to start at; "": the darkroom. */
  path?: string;
  /** What this device sees; `null`: all devices. */
  device?: string | null;
  /** How many levels below `path`; all when not given. */
  depth?: number;
}

/** The darkroom as the server knows it, answered at once. */
export function readTree({ path = "", device = null, depth }: TreeOf = {}) {
  const query = new URLSearchParams();
  if (path) query.set("path", path);
  if (device !== null) query.set("device", device);
  if (depth !== undefined) query.set("depth", String(depth));
  const asked = query.size ? `?${query}` : "";
  return ask<TreeReply>(`/api/darkroom/tree${asked}`);
}
/** Ask for the folder at *path* to be read again; "": everything. */
export const refresh = (path: string) =>
  send<null>("/api/darkroom/refresh", { path } satisfies RefreshRequest);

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
  send<SaveSettingsReply>("/api/settings", texts, undefined, "PUT");
export const chooseFolder = (text: string) =>
  send<ChosenFolderReply>("/api/settings/choose-folder", {
    text,
  } satisfies ChooseFolderRequest);

const open = (what: OpenWhat, path: string, name: string | null = null) =>
  send<FolderReply>("/api/open", { path, what, name } satisfies OpenRequest);

export const openFolder = (path: string) => open("folder", path);
export const cullFolder = (path: string) => open("cull", path);
export const editFolder = (path: string) => open("edit", path);
export const openAlbum = (path: string) => open("album", path);
export const openArchiveFolder = (path: string) => open("archive_folder", path);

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

export const readDevices = () => ask<KnownDevices>("/api/devices");

/** One side of a publish clash: the file *name* of the batch at *path*. */
export const openPublishFile = (path: string, name: string) =>
  open("file_to_publish", path, name);
export const openAlbumFile = (path: string, name: string) =>
  open("file_in_album", path, name);

export const answerClosing = (answer: CloseRequest["answer"]) =>
  send<ClosingReply>("/api/close", { answer } satisfies CloseRequest);

export interface EventHandlers {
  job(job: JobReply): void;
  /** What the server knows of the darkroom has changed. */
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
