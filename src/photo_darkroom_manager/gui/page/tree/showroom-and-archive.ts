// How the buttons that open an album and an archive folder look, and what they
// say, from what the tree says of each batch and device's folder. Not knowing
// is never shown as "there is none".

import type { AreaFolder } from "$server/types";

import type { ShownFolder } from "./device-view";

export type OutsideArea = "showroom" | "archive";

const answer = (
  folder: ShownFolder,
  area: OutsideArea,
): AreaFolder | null =>
  area === "showroom" ? folder.album : folder.archive_folder;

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

/** Why it is not known whether *folder* is in *area*, if a reason is known. */
export function whyUnknown(
  folder: ShownFolder,
  area: OutsideArea,
): string | undefined {
  const found = answer(folder, area);
  return found?.there === null && found.problem
    ? sentence(found.problem)
    : undefined;
}

export function areaButton(
  folder: ShownFolder,
  area: OutsideArea,
): AreaButton {
  const words = WORDS[area];
  const unknown = whyUnknown(folder, area);
  if (unknown !== undefined) return { state: "faded", tooltip: unknown };
  const there = answer(folder, area)?.there;
  if (there === null) return { state: "looking", tooltip: words.looking };
  return there
    ? { state: "outline", tooltip: words.there }
    : { state: "faded", tooltip: words.absent };
}

/** True when *folder* is known to have one in *area*. */
export const isIn = (folder: ShownFolder, area: OutsideArea): boolean =>
  !!answer(folder, area)?.there;
