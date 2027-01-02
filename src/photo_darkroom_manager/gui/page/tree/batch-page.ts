// What the page of one batch says: the line of text in each of the three
// areas, and the folders that lead to the batch.

import type { FolderKind, FolderWithActions } from "$server/types";

import { batchOf, listed, looseWords, unreadWords } from "./folders";
import { whyUnknown } from "./showroom-and-archive";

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

/** The folder at *path*, also a batch that another folder stands for. */
export function folderAt(
  darkroom: FolderWithActions,
  path: string,
): FolderWithActions | undefined {
  return foldersDownTo(darkroom, path).at(-1) ?? batchAt(darkroom, path);
}

/** The entry for the batch at *path*: itself, or what stands for it. */
export function batchEntry(
  darkroom: FolderWithActions,
  path: string,
): FolderWithActions | undefined {
  return darkroom.children
    .flatMap((year) => year.children)
    .find((folder) => batchOf(folder)?.path === path);
}

/**
 * The batch at *path* with the folders directly in it, of every device:
 * *whole* when that is the one, else as *darkroom* has or carries it.
 */
export function batchAt(
  darkroom: FolderWithActions,
  path: string,
  whole?: FolderWithActions,
): FolderWithActions | undefined {
  if (whole?.path === path) return whole;
  const entry = batchEntry(darkroom, path);
  return entry && batchOf(entry);
}

/**
 * What else is in the batch of the device's folder at *path*, which may be
 * gone by now: the folders of the other devices, and the project folders.
 */
export function besides(
  darkroom: FolderWithActions,
  path: string,
  whole?: FolderWithActions,
): { devices: string[]; projects: string[] } {
  const above = path.slice(0, Math.max(0, path.lastIndexOf("/")));
  const batch = batchAt(darkroom, above, whole);
  const named = (kind: FolderKind) =>
    (batch?.children ?? [])
      .filter((child) => child.kind === kind && child.path !== path)
      .map((child) => child.name);
  return { devices: named("device"), projects: named("project") };
}

/** What is hidden of a batch while one device's folder stands for it. */
export function hiddenOf({ batch, path }: FolderWithActions): string[] {
  return (batch?.children ?? [])
    .filter((child) => child.path !== path)
    .map((child) => child.name);
}

export function darkroomLine(batch: FolderWithActions): string {
  const loose = looseWords(batch);
  return loose ? `${tidyLine(batch)}. ${loose}` : tidyLine(batch);
}

function tidyLine(batch: FolderWithActions): string {
  const untidy = batch.untidy_total;
  if (!untidy) {
    return unreadWords(batch)
      ? "Nothing known to tidy, as not all can be read"
      : "Nothing to tidy";
  }
  return untidy === 1
    ? "1 photo or video is not in PHOTOS or VIDEOS"
    : `${untidy} photos and videos are not in PHOTOS or VIDEOS`;
}

export function showroomLine(batch: FolderWithActions): string {
  const waiting = batch.to_publish;
  const none = unreadWords(batch)
    ? "Nothing known in PUBLISH, as not all can be read"
    : "Nothing in PUBLISH";
  const line = waiting ? `${files(waiting)} in PUBLISH` : none;
  const unknown = whyUnknown(batch.batch ?? batch, "showroom");
  return unknown ? `${line}. ${unknown}` : line;
}

function whatMoves(batch: FolderWithActions): string {
  if (!batch.batch) return "Moves the whole batch, every folder in it";
  // In a device's view, a batch that could not be read stands for itself.
  if (batch.kind === "batch") return "Which folders it has is not known";
  const stay = hiddenOf(batch);
  const moves = `Moves ${batch.name} only`;
  if (!stay.length) return moves;
  return `${moves}. ${listed(stay)} ${stay.length > 1 ? "stay" : "stays"}`;
}

export function archiveLine(batch: FolderWithActions): string {
  const waiting = batch.to_publish;
  const unpublished = `PUBLISH still holds ${files(waiting)}, not published yet`;
  // That other devices stay is said in any case.
  const line = !waiting
    ? whatMoves(batch)
    : batch.batch
      ? `${whatMoves(batch)}. ${unpublished}`
      : unpublished;
  const unknown = whyUnknown(batch, "archive");
  return unknown ? `${line}. ${unknown}` : line;
}
