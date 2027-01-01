// What the page of one batch says: the line of text in each of the three
// areas, and the folders that lead to the batch.

import type { FolderWithActions } from "$server/types";

import { filesToPublish, looseWords } from "./folders";
import { whyUnknown, type Whereabouts } from "./whereabouts";

const files = (count: number) => `${count} ${count === 1 ? "file" : "files"}`;

/** The folders from the year down to the one at *path*; none if not there. */
export function foldersDownTo(
  darkroom: FolderWithActions,
  path: string,
): FolderWithActions[] {
  for (const child of darkroom.children) {
    if (child.path === path) return [child];
    const below = foldersDownTo(child, path);
    if (below.length) return [child, ...below];
  }
  return [];
}

/** The other devices with a folder in the batch of the one at *path*. */
export function otherDevices(
  darkroom: FolderWithActions,
  path: string,
): string[] {
  const batch = foldersDownTo(darkroom, path).at(-2);
  if (batch?.kind !== "batch") return [];
  return batch.children
    .filter((child) => child.kind === "device" && child.path !== path)
    .map((child) => child.name);
}

export function darkroomLine(batch: FolderWithActions): string {
  const loose = looseWords(batch);
  return loose ? `${tidyLine(batch)}. ${loose}` : tidyLine(batch);
}

function tidyLine(batch: FolderWithActions): string {
  const untidy = batch.untidy_total;
  if (!untidy) return "Nothing to tidy";
  return untidy === 1
    ? "1 photo or video is not in PHOTOS or VIDEOS"
    : `${untidy} photos and videos are not in PHOTOS or VIDEOS`;
}

export function showroomLine(
  batch: FolderWithActions,
  where: Whereabouts,
): string {
  const waiting = filesToPublish(batch);
  const line = waiting ? `${files(waiting)} in PUBLISH` : "Nothing in PUBLISH";
  const unknown = whyUnknown(where, batch.path, "showroom");
  return unknown ? `${line}. ${unknown}` : line;
}

export function archiveLine(
  batch: FolderWithActions,
  where: Whereabouts,
): string {
  const waiting = filesToPublish(batch);
  const line = waiting
    ? `PUBLISH still holds ${files(waiting)}, not published yet`
    : "Moves the whole batch, every folder in it";
  const unknown = whyUnknown(where, batch.path, "archive");
  return unknown ? `${line}. ${unknown}` : line;
}
