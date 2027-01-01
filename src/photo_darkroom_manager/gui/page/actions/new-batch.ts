// New batch: the words of its dialog and its two requests, and what it starts
// with. The one module of the page that knows what starting a batch is.

import * as server from "$server/api";
import type { FolderWithActions, NewBatchPreviewReply } from "$server/types";

import type { Answer, Fields, NameForm } from "./name-dialog.svelte";

export const devicesOf = (darkroom: FolderWithActions): string[] =>
  darkroom.children.filter((f) => f.kind === "device").map((f) => f.name);

const two = (n: number) => String(n).padStart(2, "0");

/** The date of *now*, on this computer's clock. */
export const localDate = (now: Date): string =>
  `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;

/** *device* is the one asked for; without it, the only one there is. */
export function startingFields(
  devices: string[],
  device: string | undefined,
  now = new Date(),
): Fields {
  const only = devices.length === 1 ? devices[0] : undefined;
  return { device: device ?? only ?? "", date: localDate(now), title: "" };
}

export function answerOf(
  preview: NewBatchPreviewReply,
  fields: Fields,
): Answer {
  return {
    paths: [{ label: "Makes", path: preview.path }],
    note: preview.new_device
      ? `This makes a new device, ${preview.device}.`
      : null,
    idle: null,
    async run() {
      const { path } = await server.createBatch({
        ...fields,
        fingerprint: preview.fingerprint,
      });
      return { path, from: null, line: (name) => `${name} created` };
    },
  };
}

export const newBatchForm: NameForm = {
  title: "New batch",
  button: "Create batch",
  folderNotChanged:
    "The folder could not be created. Check that the darkroom can be " +
    "written to, then try again.",
  async check(fields) {
    return answerOf(await server.previewNewBatch(fields), fields);
  },
};
