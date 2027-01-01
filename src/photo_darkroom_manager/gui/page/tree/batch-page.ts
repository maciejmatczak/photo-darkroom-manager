// What the page of one batch says: the line of text in each of the three
// areas, and the folders that lead to the batch.

import type { FolderKind, FolderWithActions } from "$server/types";

import type { ShownFolder } from "./device-view";
import { filesToPublish, listed, looseWords } from "./folders";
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

/**
 * What else is in the batch of the device's folder at *path*, which may be
 * gone by now: the folders of the other devices, and the project folders.
 */
export function besides(
  darkroom: FolderWithActions,
  path: string,
): { devices: string[]; projects: string[] } {
  const above = path.slice(0, Math.max(0, path.lastIndexOf("/")));
  const batch = foldersDownTo(darkroom, above).at(-1);
  const named = (kind: FolderKind) =>
    (batch?.kind === "batch" ? batch.children : [])
      .filter((child) => child.kind === kind && child.path !== path)
      .map((child) => child.name);
  return { devices: named("device"), projects: named("project") };
}

/** What is hidden of a batch while one device's folder stands for it. */
export function hiddenOf({ joined, path }: ShownFolder): string[] {
  return (joined?.batch.children ?? [])
    .filter((child) => child.path !== path)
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
  batch: ShownFolder,
  where: Whereabouts,
): string {
  const waiting = filesToPublish(batch);
  const line = waiting ? `${files(waiting)} in PUBLISH` : "Nothing in PUBLISH";
  const unknown = whyUnknown(
    where,
    batch.joined?.batch.path ?? batch.path,
    "showroom",
  );
  return unknown ? `${line}. ${unknown}` : line;
}

function whatMoves(batch: ShownFolder): string {
  if (!batch.joined) return "Moves the whole batch, every folder in it";
  const stay = hiddenOf(batch);
  const moves = `Moves ${batch.joined.device} only`;
  if (!stay.length) return moves;
  return `${moves}. ${listed(stay)} ${stay.length > 1 ? "stay" : "stays"}`;
}

export function archiveLine(
  batch: ShownFolder,
  where: Whereabouts,
): string {
  const waiting = filesToPublish(batch);
  const unpublished = `PUBLISH still holds ${files(waiting)}, not published yet`;
  // That other devices stay is said in any case.
  const line = !waiting
    ? whatMoves(batch)
    : batch.joined
      ? `${whatMoves(batch)}. ${unpublished}`
      : unpublished;
  const unknown = whyUnknown(where, batch.path, "archive");
  return unknown ? `${line}. ${unknown}` : line;
}
