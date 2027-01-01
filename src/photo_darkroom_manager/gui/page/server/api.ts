// The requests of server/api.py, typed by the types generated from it.

import type {
  AppFailedReply,
  BatchWhereabouts,
  FolderReply,
  FolderRequest,
  FolderWithActions,
  RefusalReply,
  SetupState,
} from "./types";

/** The core said no, and changed nothing; the message says why. */
export class Refused extends Error {
  readonly kind: string;

  constructor(reply: RefusalReply) {
    super(reply.message);
    this.kind = reply.kind;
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

/** Asks for something to be done with the folder whose id is *path*. */
const onFolder = (address: string) => (path: string) =>
  ask<FolderReply>(address, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path } satisfies FolderRequest),
  });

export const readSetup = () => ask<SetupState>("/api/setup");

export const readDarkroom = () => ask<FolderWithActions>("/api/darkroom");

export const readWhereabouts = () =>
  ask<BatchWhereabouts[]>("/api/whereabouts");

export const openFolder = onFolder("/api/open");
export const cullFolder = onFolder("/api/cull");
export const editFolder = onFolder("/api/edit");
export const openAlbum = onFolder("/api/open-album");
export const openArchiveFolder = onFolder("/api/open-archive-folder");
