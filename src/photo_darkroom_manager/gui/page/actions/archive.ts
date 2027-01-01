// Archive: the words of its preview and result, and its two requests. The one
// module of the page that knows what archiving is.

import * as server from "$server/api";
import type { ArchivePreview, ArchiveRunReply } from "$server/types";

import { listed } from "$tree/folders";

import {
  below,
  leftAlone,
  errorResult,
  type ChangingAction,
  type Open,
  type Previewed,
  type PreviewWords,
  type ResultWords,
} from "./changing";
import { files, plural } from "./run-words";

/** What is not archived with the folder at a path. */
export type StaysBehind = (path: string) => string[];

const stayed = (names: string[], stay: [string, string]) =>
  names.length ? `${listed(names)} ${stay[names.length > 1 ? 1 : 0]}` : "";

export function previewWords(
  preview: ArchivePreview,
  name: string,
  staying: string[] = [],
): PreviewWords {
  const { path, archive_path, already_there, clashes, blockers, left_alone } =
    preview;
  const moving = preview.files + already_there;
  const clashing = clashes.length;
  const blocked = blockers.reduce((sum, b) => sum + b.holds_back, 0);
  const start = moving ? `Archive ${files(moving)}` : null;

  const notes = [];
  const together = [...preview.devices, ...preview.project_folders];
  if (together.length > 1) {
    notes.push(`The folders ${together.join(", ")} move together.`);
  }
  if (moving && staying.length) {
    notes.push(`${stayed(staying, ["stays", "stay"])} in the darkroom.`);
  }
  if (already_there) {
    notes.push(
      already_there === 1
        ? "1 of them is already in the archive: only your copy in the " +
            "darkroom is removed."
        : `${plural(already_there, "file").split(" ")[0]} of them are already in the archive: only ` +
            "your copies in the darkroom are removed.",
    );
  }
  const held = clashing + blocked;

  return {
    from: { title: name, detail: path },
    to: { title: "Archive", detail: archive_path },
    title: `Archive ${name}?`,
    count: moving ? files(moving) : null,
    nothing: moving
      ? null
      : held
        ? "Nothing can be archived: every file has a name that is taken, or " +
          "a file is in the way."
        : left_alone.length
          ? "Nothing can be archived: what is here is in no device's folder."
          : "Nothing to archive: there are no files here.",
    notes,
    clashes: clashing
      ? {
          title:
            clashing === 1
              ? "1 file has a name that is taken in the archive"
              : `${files(clashing)} have a name that is taken in the archive`,
          items: clashes.map(({ file }) => ({
            names: [below(path, file)],
            why: ["The archive holds another file of this name"],
          })),
        }
      : null,
    more: blockers.length
      ? [
          {
            title:
              blockers.length === 1
                ? "A file in the archive is where a folder must go"
                : `${plural(blockers.length, "file")} in the archive are ` +
                  "where folders must go",
            items: blockers.map(({ archive_file, holds_back }) => ({
              names: [archive_file],
              why: [`holds back ${files(holds_back)}`],
            })),
          },
        ]
      : [],
    choices:
      held && moving
        ? [
            {
              value: "skip",
              label: "Leave those in the darkroom, archive the rest",
            },
          ]
        : [],
    leftAlone: leftAlone(path, left_alone),
    warnings: preview.from_publish
      ? [
          `PUBLISH still holds ${files(preview.from_publish)}: ` +
            `${preview.from_publish === 1 ? "it goes" : "they go"} to the ` +
            "archive, not to the showroom.",
        ]
      : [],
    start,
  };
}

/** What an archive run did, in the report's numbers; none is worked out here. */
export function resultWords(
  run: ArchiveRunReply,
  staying: string[] = [],
): ResultWords {
  const report = run.report;
  const folder: Open = { action: "open", path: run.path, label: "Open folder" };
  const kept: Open = {
    action: "open_archive",
    path: run.path,
    label: "Open archive folder",
  };
  // After an error nothing says whether the folder is still there.
  if (!report) {
    return { ...errorResult("Archive", run), opens: [kept, folder] };
  }

  const { archived, failed, skipped, not_reached, kept_folders, path } = report;
  const what = archived ? `${files(archived)} archived` : "Nothing was archived";
  const lines = [
    archived ? `${files(archived)} moved into the archive.` : `${what}.`,
  ];
  const short = [];
  if (failed.length) {
    const count = files(failed.length);
    const were = failed.length === 1 ? "it was" : "they were";
    lines.push(`${count} could not be moved and stayed where ${were}.`);
    short.push(`${count} could not be moved`);
  }
  if (skipped) {
    const count = files(skipped);
    lines.push(
      `${count} left in the darkroom: the name is taken in the archive, or a ` +
        "file there is in the way.",
    );
    short.push(`${count} left in the darkroom`);
  }
  if (not_reached) {
    const count = files(not_reached);
    const why = report.stopped === "you stopped it" ? ", as you stopped it" : "";
    lines.push(`${count} not reached${why}. Archive again to finish.`);
    short.push(`${count} not reached`);
  }
  if (kept_folders.length) {
    const count = plural(kept_folders.length, "empty folder");
    lines.push(
      `${count} could not be removed: another program may be holding ` +
        `${kept_folders.length === 1 ? "it" : "them"} open.`,
    );
    short.push(`${count} could not be removed`);
  }
  lines.push(`In the archive: ${report.archive_path}`);
  const clean = !short.length;
  return {
    title: not_reached ? `Stopped: ${what}` : what,
    lines,
    clean,
    line: clean
      ? staying.length
        ? `${what}. ${listed(staying)} stayed in the darkroom`
        : what
      : `Archive of ${run.name}: ${short.join(", ")}`,
    failed: failed.map(({ file, reason }) => ({
      names: [below(path, file)],
      why: [reason],
    })),
    more: kept_folders.length
      ? [
          {
            title: "Folders that could not be removed",
            items: kept_folders.map((kept_folder) => ({
              names: [kept_folder],
              why: ["empty"],
            })),
          },
        ]
      : [],
    leftAlone: leftAlone(path, report.left_alone),
    log: report.log,
    // A run that left nothing behind removed the folder.
    opens: clean && !report.left_alone.length ? [kept] : [kept, folder],
  };
}

/** *staysBehind* is asked when the words are made, so it may change. */
export const archiving = (staysBehind: StaysBehind): ChangingAction => ({
  key: "archive",
  name: "Archive",
  doing: "Archiving",
  async preview(path, folderName): Promise<Previewed> {
    const preview = await server.previewArchive(path);
    return {
      path: preview.path,
      words: previewWords(preview, folderName, staysBehind(preview.path)),
      start: (choice) =>
        server.startArchive({
          path: preview.path,
          fingerprint: preview.fingerprint,
          choice: choice === "skip" ? "skip" : "stop",
        }),
    };
  },
  ends: (run) => ({
    from: { title: run.name, detail: run.path },
    to: { title: "Archive", detail: "its place in the archive" },
  }),
  result: (run) => resultWords(run as ArchiveRunReply, staysBehind(run.path)),
});
