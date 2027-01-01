// What is known about a batch outside the darkroom, and how the two buttons
// that open its album and archive folder look because of it. Not knowing is
// never shown as "there is none".

import type { AreaFolder, BatchWhereabouts } from "$server/types";

export type Whereabouts =
  | { state: "looking" }
  | { state: "failed"; reason: string }
  | { state: "known"; batches: ReadonlyMap<string, BatchWhereabouts> };

export type OutsideArea = "showroom" | "archive";

export const LOOKING: Whereabouts = { state: "looking" };

export const knownWhereabouts = (batches: BatchWhereabouts[]): Whereabouts => ({
  state: "known",
  batches: new Map(batches.map((batch) => [batch.path, batch])),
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

/** Why it is not known whether the batch at *path* is in *area*, if so. */
export function whyUnknown(
  where: Whereabouts,
  path: string,
  area: OutsideArea,
): string | undefined {
  if (where.state === "failed") return where.reason;
  if (where.state === "looking") return undefined;
  const batch = where.batches.get(path);
  if (!batch) return "Press Refresh to look for it";
  const folder = folderIn(batch, area);
  return folder.there === null ? sentence(folder.problem ?? "") : undefined;
}

const folderIn = (batch: BatchWhereabouts, area: OutsideArea): AreaFolder =>
  area === "showroom" ? batch.album : batch.archive_folder;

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
  const batch = where.state === "known" ? where.batches.get(path) : undefined;
  return batch && folderIn(batch, area).there
    ? { state: "outline", tooltip: words.there }
    : { state: "faded", tooltip: words.absent };
}

/** The other devices whose batch goes to the same album as this one. */
export function albumSharedWith(where: Whereabouts, path: string): string[] {
  return where.state === "known"
    ? (where.batches.get(path)?.album_shared_with ?? [])
    : [];
}
