// What the page shows about one folder, worked out from what the server sent.

import type { Counts, FolderWithActions } from "$server/types";

/** The files waiting to be published: those directly in a batch's PUBLISH. */
export function filesToPublish(folder: FolderWithActions): number {
  let files = 0;
  for (const child of folder.children) {
    if (child.kind !== "publish" || !child.here) continue;
    files += child.here.files;
  }
  return files;
}

/** What each of a row's counts is, for its tooltip. */
export function countWords({ sidecars }: Counts) {
  const along =
    sidecars === 1 ? "1 sidecar comes" : `${sidecars} sidecars come`;
  return {
    photos: sidecars ? `photos; ${along} with the photos and videos` : "photos",
    videos: "videos",
    other: "other files",
  };
}

/** What a batch's size bar measures: its photos and videos. */
export function photosAndVideos(folder: FolderWithActions): number {
  return folder.total ? folder.total.photos + folder.total.videos : 0;
}

/**
 * Why a folder is not part of the layout, in plain words. The server marks
 * it; only the folder it sits in says which rule its name misses.
 */
export function whyNotABatch(parent: FolderWithActions): string {
  return parent.kind === "device"
    ? "A year folder is named with four digits, like 2026"
    : "Name needs a date, like 2026-08";
}

/** The totals above the tree. */
export function darkroomTotals(darkroom: FolderWithActions) {
  let toPublish = 0;
  let biggestBatch = 0;
  const batches = { untidy: 0, publish: 0 };
  let notBatches = 0;

  const visit = (folder: FolderWithActions) => {
    if (folder.kind === "unrecognised") notBatches += 1;
    if (folder.kind === "batch") {
      const waiting = filesToPublish(folder);
      toPublish += waiting;
      if (waiting > 0) batches.publish += 1;
      if (folder.untidy_total > 0) batches.untidy += 1;
      biggestBatch = Math.max(biggestBatch, photosAndVideos(folder));
      return;
    }
    folder.children.forEach(visit);
  };
  visit(darkroom);

  return {
    photos: darkroom.total?.photos ?? 0,
    videos: darkroom.total?.videos ?? 0,
    untidy: darkroom.untidy_total,
    toPublish,
    biggestBatch,
    /** How many folders each filter keeps. */
    matching: { ...batches, odd: notBatches },
  };
}
