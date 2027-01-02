// Made-up folders, for the tests and the page of building blocks.

import type {
  Action,
  AreaFolder,
  Counts,
  FolderKind,
  FolderWithActions,
} from "$server/types";

const WHERE_WORK_IS: Action[] = ["open", "tidy", "cull", "edit", "archive"];
const ACTIONS: Record<FolderKind, Action[]> = {
  darkroom: ["open", "new_batch"],
  year: ["open"],
  batch: ["open", "rename", "add_device", "tidy", "publish", "archive"],
  device: [...WHERE_WORK_IS, "publish"],
  project: ["open", "archive"],
  publish: ["open"],
  bucket: WHERE_WORK_IS,
  subfolder: WHERE_WORK_IS,
  unrecognised: ["open"],
};

interface Contents {
  photos?: number;
  videos?: number;
  sidecars?: number;
  other?: number;
  /** Every file; one to each photo, video, sidecar and other when not given. */
  files?: number;
  untidy?: number;
}

const titleOf = (path: string) => {
  const parts = path.split("/");
  return parts.length > 2 ? parts.slice(1).join(" / ") : parts.at(-1)!;
};

/** A folder as the server would send it, with its sums worked out. */
export function folder(
  path: string,
  kind: FolderKind,
  contents: Contents = {},
  children: FolderWithActions[] = [],
): FolderWithActions {
  const { photos = 0, videos = 0, sidecars = 0, other = 0 } = contents;
  const { files = photos + videos + sidecars + other, untidy = 0 } = contents;
  const known = kind !== "unrecognised";
  const here: Counts | null = known
    ? { photos, videos, sidecars, other, files }
    : null;
  const total = here && { ...here };
  let untidyTotal = untidy;
  let toPublish = 0;
  for (const child of children) {
    untidyTotal += child.untidy_total;
    toPublish += child.to_publish;
    // PUBLISH holds exports of photos already counted.
    if (total && child.total && child.kind !== "publish") {
      total.photos += child.total.photos;
      total.videos += child.total.videos;
      total.sidecars += child.total.sidecars;
      total.other += child.total.other;
      total.files += child.total.files;
    }
  }
  return {
    path,
    name: path.slice(path.lastIndexOf("/") + 1),
    title: titleOf(path),
    kind,
    here,
    total,
    untidy_here: untidy,
    untidy_total: untidyTotal,
    to_publish: kind === "publish" ? files : toPublish,
    child_count: children.length,
    album: kind === "batch" ? NOT_LOOKED_AT : null,
    archive_folder:
      kind === "batch" || kind === "device" ? NOT_LOOKED_AT : null,
    problem: null,
    unread: [],
    batch: null,
    children,
    actions: ACTIONS[kind],
  };
}

/** The folder of *device* in *batch* as that device's view has it. */
export function asSeenBy(
  batch: FolderWithActions,
  device: string,
): FolderWithActions {
  const own = batch.children.find((child) => child.name === device)!;
  const carried = batch.children.map((child) => ({ ...child, children: [] }));
  return { ...own, batch: { ...batch, children: carried } };
}

const NOT_LOOKED_AT: AreaFolder = { there: null, problem: null };

type Areas = Partial<Pick<FolderWithActions, "album" | "archive_folder">>;

/** *darkroom* with what is said of the albums and archive folders, by path. */
export const withAreas = (
  darkroom: FolderWithActions,
  said: Record<string, Areas>,
): FolderWithActions => ({
  ...darkroom,
  ...said[darkroom.path],
  children: darkroom.children.map((child) => withAreas(child, said)),
});

const walk = "2026/2026-10-12 Walk";
const mountains = "2026/2026-09 Mountains";
const lake = "2026/2026-08 Lake";

export const sampleDarkroom = folder(".", "darkroom", {}, [
  folder("2026", "year", {}, [
    folder(walk, "batch", {}, [
      folder(`${walk}/Camera`, "device", { photos: 12, sidecars: 3, untidy: 12 }, [
        folder(`${walk}/Camera/PHOTOS`, "bucket", {
          photos: 63,
          sidecars: 63,
          files: 189,
        }),
        folder(`${walk}/Camera/PUBLISH`, "publish", { photos: 9 }),
      ]),
      folder(`${walk}/Phone`, "device", {}, [
        folder(`${walk}/Phone/PHOTOS`, "bucket", { photos: 20 }),
      ]),
    ]),
    folder(mountains, "batch", { photos: 2 }, [
      folder(`${mountains}/Camera`, "device", {}, [
        folder(`${mountains}/Camera/PHOTOS`, "bucket", { photos: 374 }),
      ]),
    ]),
    folder(lake, "batch", {}, [
      folder(`${lake}/Phone`, "device", {}, [
        folder(`${lake}/Phone/PUBLISH`, "publish", { photos: 5 }),
      ]),
    ]),
    folder("2026/holiday pics", "unrecognised"),
  ]),
]);
