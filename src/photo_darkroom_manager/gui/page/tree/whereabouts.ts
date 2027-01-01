// What is known about a batch and its devices outside the darkroom, and how the
// buttons that open an album and an archive folder look because of it. Not knowing is
// never shown as "there is none".

import type { AreaFolder, BatchWhereabouts } from "$server/types";

export type Whereabouts =
  | { state: "looking" }
  | { state: "failed"; reason: string }
  | { state: "known"; places: ReadonlyMap<string, Places> };

/** Where a batch or a device's folder is; only a batch has an album. */
type Places = Partial<Record<OutsideArea, AreaFolder>>;

export type OutsideArea = "showroom" | "archive";

export const LOOKING: Whereabouts = { state: "looking" };

export const knownWhereabouts = (batches: BatchWhereabouts[]): Whereabouts => ({
  state: "known",
  places: new Map(
    batches.flatMap(({ path, album, archive_folder, devices }) => [
      [path, { showroom: album, archive: archive_folder }] as const,
      ...devices.map(
        (device) => [device.path, { archive: device.archive_folder }] as const,
      ),
    ]),
  ),
});

const WORDS = {
  showroom: {
    there: "Open album",
    absent: "No album yet",
    looking: "Looking for the album…",
  },
  archive: {
    there: "Open archive folder",
    absent: "Nothing archived yet",
    looking: "Looking in the archive…",
  },
};

export interface AreaButton {
  state: "outline" | "faded" | "looking";
  tooltip: string;
}

const sentence = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

/** Why it is not known whether the folder at *path* is in *area*, if so. */
export function whyUnknown(
  where: Whereabouts,
  path: string,
  area: OutsideArea,
): string | undefined {
  if (where.state === "failed") return where.reason;
  if (where.state === "looking") return undefined;
  const folder = where.places.get(path)?.[area];
  if (!folder) return "Press Refresh to look for it";
  return folder.there === null ? sentence(folder.problem ?? "") : undefined;
}

export function areaButton(
  where: Whereabouts,
  path: string,
  area: OutsideArea,
): AreaButton {
  const words = WORDS[area];
  if (where.state === "looking") {
    return { state: "looking", tooltip: words.looking };
  }
  const unknown = whyUnknown(where, path, area);
  if (unknown !== undefined) return { state: "faded", tooltip: unknown };
  return isIn(where, path, area)
    ? { state: "outline", tooltip: words.there }
    : { state: "faded", tooltip: words.absent };
}

/** True when the folder at *path* is known to have one in *area*. */
export const isIn = (
  where: Whereabouts,
  path: string,
  area: OutsideArea,
): boolean =>
  where.state === "known" && !!where.places.get(path)?.[area]?.there;
