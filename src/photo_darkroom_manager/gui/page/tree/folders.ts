// What the page shows about one folder, worked out from what the server sent.
//
// In a device's view one entry is a batch and that device's folder in it: it
// is the folder, and carries the batch (`batch`), under whose name it shows.

import type { Counts, FolderWithActions } from "$server/types";

/** What a row is called: by the batch it stands for, else by its own name. */
export const shownName = (folder: FolderWithActions): string =>
  folder.batch?.name ?? folder.name;

/** The batch that *folder* is, or stands for. */
export const batchOf = (
  folder: FolderWithActions,
): FolderWithActions | undefined =>
  folder.batch ?? (folder.kind === "batch" ? folder : undefined);

/** Why the numbers of *folder* are not certain; empty: they are. */
export function unreadWords({ unread }: FolderWithActions): string {
  const named = unread
    .slice(0, 3)
    .map(({ path, reason }) => `${path} cannot be read: ${reason}`);
  if (unread.length > named.length) {
    named.push(`and ${unread.length - named.length} more`);
  }
  return named.join("; ");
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

/** A batch in the list to choose one from. */
export interface BatchToChoose {
  path: string;
  name: string;
  devices: string[];
}

/** Every batch with the devices it has, newest first. */
export function batchesOf(darkroom: FolderWithActions): BatchToChoose[] {
  return darkroom.children
    .flatMap((year) => year.children)
    .filter((folder) => folder.kind === "batch")
    .map(({ path, name, children }) => ({
      path,
      name,
      devices: children
        .filter((child) => child.kind === "device")
        .map((child) => child.name),
    }))
    .sort((a, b) => (a.name < b.name ? 1 : -1));
}

/** Names in a sentence: "Phone, Drone and Resolve". */
export const listed = (names: string[]): string =>
  names.length > 1
    ? `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`
    : names.join("");

/** What a batch says about photos and videos that lie in no device's folder. */
export function looseWords(folder: FolderWithActions): string {
  if (folder.kind !== "batch" || !folder.here) return "";
  const loose = folder.here.photos + folder.here.videos;
  if (!loose) return "";
  return loose === 1
    ? "1 photo or video is in no device's folder"
    : `${loose} photos and videos are in no device's folder`;
}

/**
 * Why a folder is not part of the layout, in plain words. The server marks
 * it; only the folder it sits in says which rule its name misses.
 */
export function whyNotRecognised(parent: FolderWithActions): string {
  if (parent.kind === "darkroom") {
    return "A year folder is named with four digits, like 2026";
  }
  return parent.kind === "batch"
    ? "Belongs in a device's folder, like Camera"
    : "Name needs a date, like 2026-08";
}

/** The totals above the tree. */
export function darkroomTotals(darkroom: FolderWithActions) {
  let biggestBatch = 0;
  const devices = { untidy: 0, publish: 0 };
  let notRecognised = 0;

  const visit = (folder: FolderWithActions) => {
    if (folder.kind === "unrecognised") notRecognised += 1;
    if (batchOf(folder)) {
      biggestBatch = Math.max(biggestBatch, photosAndVideos(folder));
    }
    if (folder.kind === "device") {
      if (folder.to_publish > 0) devices.publish += 1;
      if (folder.untidy_total > 0) devices.untidy += 1;
      return;
    }
    folder.children.forEach(visit);
  };
  visit(darkroom);

  return {
    photos: darkroom.total?.photos ?? 0,
    videos: darkroom.total?.videos ?? 0,
    untidy: darkroom.untidy_total,
    toPublish: darkroom.to_publish,
    biggestBatch,
    /** How many folders each filter keeps. */
    matching: { ...devices, odd: notRecognised },
  };
}
