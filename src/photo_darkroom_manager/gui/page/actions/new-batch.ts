// New batch: the words of its dialog and its two requests, and what it starts
// with. The one module of the page that knows what starting a batch is.

import * as server from "$server/api";
import type { NewBatchPreviewReply } from "$server/types";

import type { Answer, Fields, NameForm } from "./name-dialog.svelte";

const two = (n: number) => String(n).padStart(2, "0");

/** The date of *now*, on this computer's clock. */
export const localDate = (now: Date): string =>
  `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;

/** A device is chosen unasked only when there is just one. */
export function startingFields(devices: string[], now = new Date()): Fields {
  const only = devices.length === 1 ? devices[0] : "";
  return { device: only, date: localDate(now), title: "" };
}

const request = ({ device, date, title }: Fields) => ({
  devices: [device],
  date,
  title,
});

/** What must be seen before the button is pressed. */
function notes({ new_batch, adds, new_devices, joins_settings }: NewBatchPreviewReply) {
  const said = [];
  if (!new_batch && adds.length) {
    said.push(`This batch exists: ${adds.join(", ")} is added to it.`);
  }
  if (joins_settings.length) {
    said.push(`${joins_settings.join(", ")} is added to your devices.`);
  } else if (new_devices.length) {
    said.push(`This makes a new device, ${new_devices.join(", ")}.`);
  }
  return said;
}

export function answerOf(
  preview: NewBatchPreviewReply,
  fields: Fields,
): Answer {
  return {
    paths: preview.adds.map((device) => ({
      label: "Makes",
      path: `${preview.path}/${device}`,
    })),
    note: notes(preview).join(" ") || null,
    idle: preview.adds.length
      ? null
      : `This batch has ${preview.devices.join(", ")} already.`,
    async run() {
      const { path, new_batch, added } = await server.createBatch({
        ...request(fields),
        fingerprint: preview.fingerprint,
      });
      return {
        path,
        from: null,
        line: (name) =>
          new_batch ? `${name} created` : `${added.join(", ")} added to ${name}`,
      };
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
    return answerOf(await server.previewNewBatch(request(fields)), fields);
  },
};
