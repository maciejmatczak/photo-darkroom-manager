// Rename: the words of its dialog and its requests. The one module of the
// page that knows what renaming is. The fields start as the core reads the
// batch's name, which the server sends.

import * as server from "$server/api";
import type { RenamePreviewReply } from "$server/types";

import type { Answer, Fields, NameForm } from "./name-dialog.svelte";

export const fieldsOf = (preview: RenamePreviewReply): Fields => ({
  device: preview.device,
  date: preview.date,
  title: preview.title ?? "",
});

export function answerOf(preview: RenamePreviewReply, fields: Fields): Answer {
  return {
    paths: [
      { label: "Now", path: preview.path },
      { label: "Becomes", path: preview.new_path },
    ],
    note: null,
    idle: preview.unchanged ? "This is the name the batch has." : null,
    async run() {
      const { path, new_path } = await server.runRename({
        path: preview.path,
        date: fields.date,
        title: fields.title,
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
): Promise<{ form: NameForm; fields: Fields }> {
  const now = await server.previewRename({ path, date: null, title: null });
  const form: NameForm = {
    title: "Rename batch",
    button: "Rename",
    folderNotChanged:
      "The folder could not be renamed, and keeps its name. A program may " +
      "have it, or a file in it, open: close it there and try again.",
    async check(fields) {
      const { date, title } = fields;
      const preview = await server.previewRename({
        path: now.path,
        date,
        title,
      });
      return answerOf(preview, fields);
    },
  };
  return { form, fields: fieldsOf(now) };
}
