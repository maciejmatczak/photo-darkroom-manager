// The requests of server/api.py, typed by the types generated from it.

import type { FolderWithActions, RefusalReply, SetupState } from "./types";

/** The core said no, and changed nothing; the message says why. */
export class Refused extends Error {
  readonly kind: string;

  constructor(reply: RefusalReply) {
    super(reply.message);
    this.kind = reply.kind;
  }
}

async function read<Reply>(address: string): Promise<Reply> {
  const response = await fetch(address).catch(() => {
    throw new Error("The app did not answer.");
  });
  if (response.status === 409) {
    throw new Refused((await response.json()) as RefusalReply);
  }
  if (response.status === 401) {
    throw new Error("Open this page from the address the app gave.");
  }
  if (!response.ok) {
    throw new Error(`The server answered ${response.status} to ${address}.`);
  }
  return (await response.json()) as Reply;
}

export const readSetup = () => read<SetupState>("/api/setup");

export const readDarkroom = () => read<FolderWithActions>("/api/darkroom");
