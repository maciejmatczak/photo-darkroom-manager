// Tidy: the words of its preview and result, and its two requests. The one
// module of the page that knows what tidying is.

import * as server from "$server/api";
import type { LeftAlone, RunReply, TidyClash, TidyPreview } from "$server/types";

import type {
  ChangingAction,
  Ends,
  Listed,
  Previewed,
  PreviewWords,
  ResultWords,
} from "./changing";
import { files, plural } from "./run-words";

/** "12 photos, 3 videos": photos and videos as the core counts them. */
function things(photos: number, videos: number): string {
  const parts = [];
  if (photos) parts.push(plural(photos, "photo"));
  if (videos) parts.push(plural(videos, "video"));
  return parts.join(", ");
}

const withFiles = (photos: number, videos: number, count: number) => {
  const what = things(photos, videos);
  return what ? `${what} (${files(count)})` : files(count);
};

/** A path of the darkroom, shortened to below *folder* when it is there. */
const below = (folder: string, path: string) =>
  path.startsWith(`${folder}/`) ? path.slice(folder.length + 1) : path;

const ends = (path: string): Ends => ({
  from: { title: "Loose photos and videos", detail: path },
  to: { title: "PHOTOS and VIDEOS", detail: "next to where they are" },
});

const leftAlone = (folder: string, left: LeftAlone[]): Listed[] =>
  left.map(({ file, reason }) => ({
    names: [below(folder, file)],
    why: [reason],
  }));

function clash(folder: string, { files, taken }: TidyClash): Listed {
  return {
    names: files.map((file) => below(folder, file)),
    why: taken.map(({ file, target, taken_by, reason }) =>
      reason === "wanted twice"
        ? `${below(folder, taken_by)} and ${below(folder, file)} would both ` +
          `become ${below(folder, target)}`
        : `${below(folder, taken_by)} is already there`,
    ),
  };
}

export function previewWords(preview: TidyPreview, name: string): PreviewWords {
  const { path, photos, videos, needs_confirmation } = preview;
  const clashing = preview.clashes.length;
  const count = needs_confirmation
    ? withFiles(photos, videos, preview.files)
    : null;
  return {
    ...ends(path),
    title: `Tidy ${name}?`,
    count,
    nothing: needs_confirmation
      ? null
      : clashing
        ? "Nothing can be moved: every photo or video that is out of place " +
          "has a name that is taken."
        : "Nothing to tidy: every photo and video is in its folder.",
    clashes: clashing
      ? {
          title:
            clashing === 1
              ? "1 photo or video has a name that is taken"
              : `${plural(clashing, "photo or video", "photos and videos")} ` +
                "have a name that is taken",
          items: preview.clashes.map((c) => clash(path, c)),
        }
      : null,
    choices:
      clashing && needs_confirmation
        ? [{ value: "skip", label: "Leave them where they are, tidy the rest" }]
        : [],
    leftAlone: leftAlone(path, preview.left_alone),
    start: count && `Tidy ${count}`,
  };
}

/** What a tidy run did, in the report's numbers; none is worked out here. */
export function resultWords(run: RunReply): ResultWords {
  const report = run.report;
  if (!report) {
    return {
      title: "Tidy ended with an error",
      lines: [
        run.error ?? "Something went wrong.",
        `${run.done} of ${files(run.total)} were handled before that. ` +
          "Refresh shows what is there now.",
      ],
      clean: false,
      line: `Tidy of ${run.name} ended with an error`,
      failed: [],
      leftAlone: [],
      log: null,
    };
  }
  const { failed, skipped, not_reached, files_moved, path } = report;
  const moved = things(report.photos_moved, report.videos_moved);
  const tidied = files_moved
    ? `${moved || files(files_moved)} tidied`
    : "Nothing was moved";
  const lines = [
    files_moved
      ? `${withFiles(report.photos_moved, report.videos_moved, files_moved)} ` +
        "moved into PHOTOS and VIDEOS."
      : "Nothing was moved.",
  ];
  const short = [];
  if (failed.length) {
    const count = files(failed.length);
    lines.push(`${count} could not be moved and stayed where it was.`);
    short.push(`${count} could not be moved`);
  }
  if (skipped) {
    const count = plural(skipped, "photo or video", "photos and videos");
    lines.push(`${count} left where it was: the name is taken.`);
    short.push(`${count} left, name taken`);
  }
  if (not_reached) {
    const count = files(not_reached);
    const why = report.stopped === "you stopped it" ? "you stopped it" : "";
    lines.push(
      `${count} not reached${why && `, as ${why}`}. Tidy again to finish.`,
    );
    short.push(`${count} not reached`);
  }
  const clean = !short.length;
  const stopped = !!not_reached;
  return {
    title: stopped ? `Stopped: ${tidied}` : tidied,
    lines: lines.map(agree),
    clean,
    line: clean ? tidied : `Tidy of ${run.name}: ${short.join(", ")}`,
    failed: failed.map(({ file, reason }) => ({
      names: [below(path, file)],
      why: [reason],
    })),
    leftAlone: leftAlone(path, report.left_alone),
    log: report.log,
  };
}

/** Makes "3 files … stayed where it was" say "they were". */
const agree = (line: string) =>
  /^1 /.test(line)
    ? line
    : line
        .replace("stayed where it was", "stayed where they were")
        .replace("left where it was: the name is", "left where they were: the names are");

export const tidy: ChangingAction = {
  key: "tidy",
  name: "Tidy",
  doing: "Tidying",
  async preview(path, folderName): Promise<Previewed> {
    const preview = await server.previewTidy(path);
    return {
      path: preview.path,
      words: previewWords(preview, folderName),
      start: (choice) =>
        server.startTidy({
          path: preview.path,
          fingerprint: preview.fingerprint,
          choice: choice === "skip" ? "skip" : "stop",
        }),
    };
  },
  ends: (run) => ends(run.path),
  result: resultWords,
};
