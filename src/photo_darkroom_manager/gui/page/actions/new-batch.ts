// New batch: the words of its dialog and its requests, and what it starts
// with. The one module of the page that knows what starting a batch is. The
// dialog makes a new batch or adds devices to one that is there; a date and
// title that are taken turn the first into the second.

import * as server from "$server/api";
import type { KnownDevices, NewBatchPreviewData } from "$server/types";

import type { Jobs } from "./jobs.svelte";
import type { Answer, Fields, NameForm } from "./name-dialog.svelte";

/** Carries out what was previewed. */
export type CarryOut = Pick<Jobs, "carryOut">;

export interface NewBatchFields extends Fields {
  /** Add to a batch that is there, *batch*, instead of naming a new one. */
  existing: boolean;
  /** The path of the batch chosen; `null`: none yet. */
  batch: string | null;
  /** The known devices ticked for a new batch. */
  make: string[];
  /** Those ticked for the batch chosen. */
  add: string[];
  /** A device typed; empty: none. */
  other: string;
}

const two = (n: number) => String(n).padStart(2, "0");

/** The date of *now*, on this computer's clock. */
export const localDate = (now: Date): string =>
  `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;

/**
 * The main device starts ticked, or the only one there is. *batch* is the one
 * to add devices to, when that is known.
 */
export function startingFields(
  { names, main }: KnownDevices,
  batch: string | null = null,
  now = new Date(),
): NewBatchFields {
  const ticked = main ?? (names.length === 1 ? names[0] : null);
  return {
    existing: batch !== null,
    batch,
    date: localDate(now),
    title: "",
    make: ticked === null ? [] : [ticked],
    add: [],
    other: "",
  };
}

/** The devices asked for, as the fields are. */
export function chosen(fields: NewBatchFields): string[] {
  const ticked = fields.existing ? fields.add : fields.make;
  const typed = fields.other.trim();
  return typed ? [...ticked, typed] : ticked;
}

/** What must be seen before the button is pressed. */
function notes(
  { new_batch, adds, new_devices, joins_settings }: NewBatchPreviewData,
  existing: boolean,
) {
  const said = [];
  if (!existing && !new_batch && adds.length) {
    const are = adds.length > 1 ? "are" : "is";
    said.push(`This batch exists: ${adds.join(", ")} ${are} added to it.`);
  }
  if (joins_settings.length) {
    said.push(`${joins_settings.join(", ")} is added to your devices.`);
  } else if (new_devices.length) {
    said.push(`This makes a new device, ${new_devices.join(", ")}.`);
  }
  return said;
}

const ADD_DEVICES = { title: "Add devices", button: "Add device" };

const adding = (adds: string[]) => ({
  title: ADD_DEVICES.title,
  button:
    adds.length > 1
      ? `Add ${adds.length} devices`
      : adds.length
        ? `Add ${adds[0]}`
        : ADD_DEVICES.button,
});

const nothingYet = (idle: string): Answer => ({
  ...ADD_DEVICES,
  paths: [],
  note: null,
  idle,
  run: () => Promise.reject(new Error(idle)),
});

export function answerOf(
  preview: NewBatchPreviewData,
  fields: NewBatchFields,
  jobs: CarryOut,
): Answer {
  const { adds, devices } = preview;
  return {
    ...(preview.new_batch ? {} : { ...adding(adds), addsTo: preview.path }),
    paths: adds.map((device, number) => ({
      label: number ? "" : "Makes",
      path: `${preview.path}/${device}`,
    })),
    note: notes(preview, fields.existing).join(" ") || null,
    idle: adds.length
      ? null
      : `This batch has ${devices.join(", ")} already. Choose a device to add.`,
    async run() {
      const devices = chosen(fields);
      const { fingerprint } = preview;
      const { path, new_batch, added } = fields.existing
        ? await jobs.carryOut<"add_devices">({
            change: { kind: "add_devices", path: preview.path, devices },
            fingerprint,
          })
        : await jobs.carryOut<"new_batch">({
            change: {
              kind: "new_batch",
              devices,
              date: fields.date,
              title: fields.title,
            },
            fingerprint,
          });
      return {
        path,
        from: new_batch ? null : path,
        line: (name) =>
          new_batch ? `${name} created` : `${added.join(", ")} added to ${name}`,
      };
    },
  };
}

export const newBatchForm = (jobs: CarryOut): NameForm<NewBatchFields> => ({
  title: "New batch",
  button: "Create batch",
  folderNotChanged:
    "The folder could not be created. Check that the darkroom can be " +
    "written to, then try again.",
  async check(fields) {
    const devices = chosen(fields);
    if (!fields.existing) {
      const { date, title } = fields;
      const preview = await server.preview<"new_batch">({
        kind: "new_batch",
        devices,
        date,
        title,
      });
      return answerOf(preview, fields, jobs);
    }
    if (fields.batch === null) {
      return nothingYet("Choose the batch to add a device to.");
    }
    if (!devices.length) return nothingYet("Choose a device to add.");
    const preview = await server.preview<"add_devices">({
      kind: "add_devices",
      path: fields.batch,
      devices,
    });
    return answerOf(preview, fields, jobs);
  },
});
