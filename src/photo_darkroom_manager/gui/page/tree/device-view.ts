// The darkroom as one device sees it. A batch and that device's folder are one
// folder here, which is the device's: its path, counts and actions, under the
// batch's name. So nothing done to it can reach a device that is hidden.

import type { Counts, FolderWithActions } from "$server/types";

import { batchesOf } from "./folders";

/** A folder as the page shows it. */
export interface ShownFolder extends FolderWithActions {
  children: ShownFolder[];
  /** Of a device's folder that stands for its batch too. */
  joined?: { batch: FolderWithActions; device: string };
}

export interface DeviceView {
  darkroom: ShownFolder;
  /** How many batches have the device, and how many are hidden. */
  found: number;
  hidden: number;
}

const isSame = (a: string, b: string) => a.toLowerCase() === b.toLowerCase();

/** *batch* and its folder of *device* as one; `undefined`: it has none. */
export function joinedWith(
  batch: FolderWithActions,
  device: string,
): ShownFolder | undefined {
  const own = batch.children.find(
    (child) => child.kind === "device" && isSame(child.name, device),
  );
  return own && { ...own, name: batch.name, joined: { batch, device: own.name } };
}

const NOTHING: Counts = { photos: 0, videos: 0, sidecars: 0, other: 0, files: 0 };

const sum = (folders: ShownFolder[]): Counts =>
  folders.reduce(
    (so_far, { total }) =>
      total
        ? {
            photos: so_far.photos + total.photos,
            videos: so_far.videos + total.videos,
            sidecars: so_far.sidecars + total.sidecars,
            other: so_far.other + total.other,
            files: so_far.files + total.files,
          }
        : so_far,
    NOTHING,
  );

/** *folder* with only *children* in it, and counts of just those. */
const holding = (
  folder: FolderWithActions,
  children: ShownFolder[],
): ShownFolder => ({
  ...folder,
  children,
  total: sum(children),
  untidy_total: children.reduce((n, child) => n + child.untidy_total, 0),
  to_publish: children.reduce((n, child) => n + child.to_publish, 0),
});

/**
 * *darkroom* with *device* alone; `null`: all of it, unchanged. A folder that
 * is not recognised stays: it may be anyone's, and has to be put right.
 */
export function deviceView(
  darkroom: FolderWithActions,
  device: string | null,
): DeviceView {
  if (device === null) return { darkroom, found: 0, hidden: 0 };
  let found = 0;
  let hidden = 0;
  const inYear = (folder: FolderWithActions): ShownFolder[] => {
    if (folder.kind !== "batch") return [folder];
    const joined = joinedWith(folder, device);
    if (joined) found += 1;
    else hidden += 1;
    return joined ? [joined] : [];
  };
  const children = darkroom.children.flatMap((folder): ShownFolder[] => {
    if (folder.kind !== "year") return [folder];
    const kept = folder.children.flatMap(inYear);
    return kept.length ? [holding(folder, kept)] : [];
  });
  return { darkroom: holding(darkroom, children), found, hidden };
}

/** The devices to choose from: *known*, then any other in a batch. */
export function devicesToView(
  darkroom: FolderWithActions,
  known: string[],
): string[] {
  const devices = [...known];
  for (const name of batchesOf(darkroom).flatMap((batch) => batch.devices)) {
    if (!devices.some((device) => isSame(device, name))) devices.push(name);
  }
  return devices;
}
