// Publish: the words of its preview and result, and its requests. The one
// module of the page that knows what publishing is.

import * as server from "$server/api";
import type {
  PublishClash,
  PublishPreview,
  PublishRunReply,
} from "$server/types";

import {
  below,
  errorResult,
  type ChangingAction,
  type Choice,
  type Ends,
  type Open,
  type Pair,
  type Previewed,
  type PreviewWords,
  type ResultWords,
} from "./changing";
import { compared, fileFacts } from "./file-words";
import { files, plural } from "./run-words";

/** Opens one side of the clash of the file *name* of a device's *folder*. */
export interface OpenClash {
  mine(folder: string, name: string): Promise<unknown>;
  album(folder: string, name: string): Promise<unknown>;
}

/** Names a file in PUBLISH; for a whole batch with the device it is from. */
const inPublish = (path: string, file: string) =>
  file.toLowerCase().startsWith(`${path}/publish/`.toLowerCase())
    ? file.slice(`${path}/publish/`.length)
    : below(path, file);

const ends = (path: string, album: string, devices: string[]): Ends => ({
  from: {
    title:
      devices.length > 1 ? `PUBLISH of ${devices.join(", ")}` : "PUBLISH",
    detail: path,
  },
  to: { title: "The album in the showroom", detail: album },
});

function pair(path: string, clash: PublishClash, open: OpenClash): Pair {
  const { file, folder, name, ours, theirs } = clash;
  const shown = inPublish(path, file);
  const [mine, album] = fileFacts(ours, theirs);
  return {
    name: shown,
    compared: compared(ours, theirs, {
      mine: "Yours",
      other: "the album's",
    }),
    sides: [
      {
        title: "Yours, in PUBLISH",
        facts: mine,
        openName: `Open yours, ${shown}`,
        open: () => open.mine(folder, name),
      },
      {
        title: "In the album now",
        facts: album,
        openName: `Open the album's ${name}`,
        open: () => open.album(folder, name),
      },
    ],
  };
}

export function previewWords(
  preview: PublishPreview,
  name: string,
  sharedWith: string[],
  open: OpenClash,
): PreviewWords {
  const { path, showroom_path, already_there, clashes, left_alone } = preview;
  const moving = preview.new + already_there;
  const clashing = clashes.length;
  const publish = moving ? `Publish ${files(moving)}` : null;

  const notes = [];
  if (already_there) {
    notes.push(
      already_there === 1
        ? "1 of them is already in the album: only your copy in PUBLISH is " +
            "removed."
        : `${plural(already_there, "file").split(" ")[0]} of them are already in the album: only ` +
            "your copies in PUBLISH are removed.",
    );
  }
  if (sharedWith.length) {
    notes.push(`The album is shared with ${sharedWith.join(", ")}.`);
  }

  const one = clashing === 1;
  const choices: Choice[] = clashing
    ? [
        {
          value: "skip",
          label: one
            ? "Leave mine where it is, in PUBLISH"
            : "Leave mine where they are, in PUBLISH",
          nothing: moving
            ? null
            : "Nothing would be published: every file here has a name that " +
              "is taken in the album.",
        },
        {
          value: "replace",
          label: one
            ? "Replace the file in the album with mine"
            : `Replace the ${files(clashing)} in the album with mine`,
          detail: one
            ? "The file that is in the album now is gone for good."
            : `The ${files(clashing)} that are in the album now are gone for ` +
              "good.",
          danger: true,
          count: files(moving + clashing),
          start: publish
            ? `${publish}, replace ${plural(clashing, "file").split(" ")[0]}`
            : `Replace ${files(clashing)}`,
          nothing: null,
        },
      ]
    : [];

  return {
    ...ends(path, showroom_path, preview.devices),
    title: `Publish ${name}?`,
    count: moving ? files(moving) : null,
    nothing: preview.needs_confirmation
      ? null
      : left_alone.length
        ? "Nothing can be published: everything in PUBLISH is left alone."
        : "Nothing to publish: PUBLISH holds no files.",
    notes,
    clashes: null,
    pairs: clashing
      ? {
          title: one
            ? "1 file has a name that is taken in the album"
            : `${files(clashing)} have a name that is taken in the album`,
          items: clashes.map((clash) => pair(path, clash, open)),
        }
      : undefined,
    choices,
    leftAlone: left_alone.map(({ file, reason }) => ({
      names: [inPublish(path, file)],
      why: [reason],
    })),
    start: publish,
  };
}

/** What a publish run did, in the report's numbers; none is worked out here. */
export function resultWords(run: PublishRunReply): ResultWords {
  const report = run.report;
  const opens: Open[] = [
    { action: "open_album", path: run.path, label: "Open album" },
    { action: "open", path: run.path, label: "Open folder" },
  ];
  if (!report) return { ...errorResult("Publish", run), opens };

  const { published, replaced, failed, skipped, not_reached, path } = report;
  const done = [
    published && `${files(published)} published`,
    replaced &&
      (published
        ? `${plural(replaced, "file").split(" ")[0]} replaced`
        : `${files(replaced)} replaced`),
  ].filter(Boolean);
  const what = done.join(", ") || "Nothing was published";

  const lines = [];
  if (published) lines.push(`${files(published)} published to the album.`);
  if (replaced) lines.push(`${files(replaced)} replaced in the album.`);
  if (!done.length) lines.push("Nothing was published.");
  const short = [];
  if (failed.length) {
    const count = files(failed.length);
    const stayed = failed.length === 1 ? "it was" : "they were";
    lines.push(`${count} could not be moved and stayed where ${stayed}.`);
    short.push(`${count} could not be moved`);
  }
  if (skipped) {
    const count = files(skipped);
    lines.push(`${count} left in PUBLISH: the name is taken in the album.`);
    short.push(`${count} left, name taken`);
  }
  if (not_reached) {
    const count = files(not_reached);
    const why = report.stopped === "you stopped it" ? ", as you stopped it" : "";
    lines.push(`${count} not reached${why}. Publish again to finish.`);
    short.push(`${count} not reached`);
  }
  lines.push(`Album: ${report.showroom_path}`);
  const clean = !short.length;
  return {
    title: not_reached ? `Stopped: ${what}` : what,
    lines,
    clean,
    line: clean ? what : `Publish of ${run.name}: ${short.join(", ")}`,
    failed: failed.map(({ file, reason }) => ({
      names: [below(path, file)],
      why: [reason],
    })),
    leftAlone: report.left_alone.map(({ file, reason }) => ({
      names: [inPublish(path, file)],
      why: [reason],
    })),
    log: report.log,
    opens,
  };
}

/**
 * *sharedWith* names the other devices whose batch goes to the same album as
 * the one at a path, as far as that is known now.
 */
export const publishing = (
  sharedWith: (path: string) => string[],
): ChangingAction => ({
  key: "publish",
  name: "Publish",
  doing: "Publishing",
  async preview(path, folderName): Promise<Previewed> {
    const preview = await server.previewPublish(path);
    const open: OpenClash = {
      mine: server.openPublishFile,
      album: server.openAlbumFile,
    };
    return {
      path: preview.path,
      // Worked out when read: which devices share the album may come late.
      get words() {
        const others = sharedWith(preview.path);
        return previewWords(preview, folderName, others, open);
      },
      start: (choice) =>
        server.startPublish({
          path: preview.path,
          fingerprint: preview.fingerprint,
          choice:
            choice === "replace" || choice === "skip" ? choice : "stop",
        }),
    };
  },
  ends: (run) => ({
    from: { title: "PUBLISH", detail: run.path },
    to: { title: "Showroom", detail: "the batch's album" },
  }),
  result: (run) => resultWords(run as PublishRunReply),
});
