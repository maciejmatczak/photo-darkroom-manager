// Made-up folders, for the tests and the page of building blocks.

import type {
  Action,
  Counts,
  FolderKind,
  FolderWithActions,
} from "$server/types";

const IN_A_BATCH: Action[] = ["open", "tidy", "cull", "edit", "archive"];
const ACTIONS: Record<FolderKind, Action[]> = {
  darkroom: ["open"],
  device: ["open", "new_batch"],
  year: ["open"],
  batch: [...IN_A_BATCH, "rename", "publish"],
  publish: ["open"],
  bucket: IN_A_BATCH,
  subfolder: IN_A_BATCH,
  unrecognised: ["open"],
};

interface Contents {
  photos?: number;
  videos?: number;
  other?: number;
  untidy?: number;
}

/** A folder as the server would send it, with its sums worked out. */
export function folder(
  path: string,
  kind: FolderKind,
  contents: Contents = {},
  children: FolderWithActions[] = [],
): FolderWithActions {
  const { photos = 0, videos = 0, other = 0, untidy = 0 } = contents;
  const known = kind !== "unrecognised";
  const here: Counts | null = known ? { photos, videos, other } : null;
  const total = here && { ...here };
  let untidyTotal = untidy;
  for (const child of children) {
    untidyTotal += child.untidy_total;
    if (total && child.total) {
      total.photos += child.total.photos;
      total.videos += child.total.videos;
      total.other += child.total.other;
    }
  }
  return {
    path,
    name: path.slice(path.lastIndexOf("/") + 1),
    kind,
    here,
    total,
    untidy_here: untidy,
    untidy_total: untidyTotal,
    children,
    actions: ACTIONS[kind],
  };
}

const walk = "Camera/2026/2026-10-12 Walk";
const lake = "Phone/2026/2026-08 Lake";

export const sampleDarkroom = folder(".", "darkroom", {}, [
  folder("Camera", "device", {}, [
    folder("Camera/2026", "year", {}, [
      folder(walk, "batch", { photos: 12, untidy: 12 }, [
        folder(`${walk}/PHOTOS`, "bucket", { photos: 63 }),
        folder(`${walk}/PUBLISH`, "publish", { photos: 9 }),
      ]),
      folder("Camera/2026/2026-09 Mountains", "batch", {}, [
        folder("Camera/2026/2026-09 Mountains/PHOTOS", "bucket", {
          photos: 376,
        }),
      ]),
      folder("Camera/2026/holiday pics", "unrecognised"),
    ]),
  ]),
  folder("Phone", "device", {}, [
    folder("Phone/2026", "year", {}, [
      folder(lake, "batch", {}, [
        folder(`${lake}/PUBLISH`, "publish", { photos: 5 }),
      ]),
    ]),
  ]),
]);
