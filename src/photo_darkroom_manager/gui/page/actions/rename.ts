// Rename: the words of its dialog and its requests. The one module of the
// page that knows what renaming is. The fields start as the core reads the
// batch's name, which the server sends.

import * as server from "$server/api";
import type { RenamePreviewData } from "$server/types";

import type { Answer, Fields, NameForm } from "./name-dialog.svelte";
import type { CarryOut } from "./new-batch";

/** The devices are only shown: a rename is for all of them. */
export interface RenameFields extends Fields {
  devices: string;
}

export const fieldsOf = (preview: RenamePreviewData): RenameFields => ({
  devices: preview.devices.join(", "),
  date: preview.date,
  title: preview.title ?? "",
});

/** What a rename leaves behind: it changes the darkroom only. */
export function keepsTheOldName(elsewhere: string[]): string | null {
  if (!elsewhere.length) return null;
  const where = elsewhere.join(" and the ");
  return `This batch is also in the ${where}, and keeps its old name there.`;
}

/** *elsewhere* is the areas that hold something of the batch. */
export function answerOf(
  preview: RenamePreviewData,
  fields: Fields,
  jobs: CarryOut,
  elsewhere: string[] = [],
): Answer {
  return {
    paths: [
      { label: "Now", path: preview.path },
      { label: "Becomes", path: preview.new_path },
    ],
    note: preview.unchanged ? null : keepsTheOldName(elsewhere),
    idle: preview.unchanged ? "This is the name the batch has." : null,
    async run() {
      const { path, new_path } = await jobs.carryOut<"rename">({
        change: {
          kind: "rename",
          path: preview.path,
          date: fields.date,
          title: fields.title,
        },
        fingerprint: preview.fingerprint,
      });
      return {
        path: new_path,
        from: path,
        line: (name) => `Renamed to ${name}`,
      };
    },
  };
}

/** Ask for the batch at *path* as it is, and make the dialog about it. */
export async function loadRename(
  path: string,
  jobs: CarryOut,
  elsewhere: string[] = [],
): Promise<{ form: NameForm<RenameFields>; fields: RenameFields }> {
  const now = await server.preview<"rename">({
    kind: "rename",
    path,
    date: null,
    title: null,
  });
  const form: NameForm<RenameFields> = {
    title: "Rename batch",
    button: "Rename",
    folderNotChanged:
      "The folder could not be renamed, and keeps its name. A program may " +
      "have it, or a file in it, open: close it there and try again.",
    async check(fields) {
      const { date, title } = fields;
      const preview = await server.preview<"rename">({
        kind: "rename",
        path: now.path,
        date,
        title,
      });
      return answerOf(preview, fields, jobs, elsewhere);
    },
  };
  return { form, fields: fieldsOf(now) };
}
