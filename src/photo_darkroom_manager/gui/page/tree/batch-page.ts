// What the page of one batch says: the line of text in each of the three
// areas, and the folders that lead to the batch.

import type { FolderWithActions } from "$server/types";

import { filesToPublish } from "./folders";
import { albumSharedWith, whyUnknown, type Whereabouts } from "./whereabouts";

const files = (count: number) => `${count} ${count === 1 ? "file" : "files"}`;

/** The folders from the device down to the one at *path*; none if not there. */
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

export function darkroomLine(batch: FolderWithActions): string {
  const untidy = batch.untidy_total;
  if (!untidy) return "Every photo and video is in its folder";
  return untidy === 1
    ? "1 photo or video is not in PHOTOS or VIDEOS"
    : `${untidy} photos and videos are not in PHOTOS or VIDEOS`;
}

export function showroomLine(
  batch: FolderWithActions,
  where: Whereabouts,
): string {
  const waiting = filesToPublish(batch);
  const parts = [waiting ? `${files(waiting)} in PUBLISH` : "Nothing in PUBLISH"];
  const others = albumSharedWith(where, batch.path);
  if (others.length) parts.push(`album shared with ${others.join(", ")}`);
  const line = parts.join(", ");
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
    : "Moves the whole batch";
  const unknown = whyUnknown(where, batch.path, "archive");
  return unknown ? `${line}. ${unknown}` : line;
}
