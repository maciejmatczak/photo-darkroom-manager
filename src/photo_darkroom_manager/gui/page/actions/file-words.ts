// A file's size and date in words, and how two files differ.

import type { SizeAndDate } from "$server/types";

const NUMBER = new Intl.NumberFormat("en");
const ONE_PLACE = new Intl.NumberFormat("en", {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});
const DATE = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
});

const UNITS = ["KB", "MB", "GB", "TB"];
const STEP = 1024;

/** "6.8 MB", in the steps the file manager uses. */
export function sizeWords(bytes: number): string {
  if (bytes < STEP) return `${bytes} ${bytes === 1 ? "byte" : "bytes"}`;
  let size = bytes / STEP;
  let unit = 0;
  while (size >= STEP && unit < UNITS.length - 1) {
    size /= STEP;
    unit += 1;
  }
  return `${ONE_PLACE.format(size)} ${UNITS[unit]}`;
}

export const dateWords = (modified: string) => DATE.format(new Date(modified));

/**
 * The date and size of each of two files. The bytes are added when the two
 * sizes differ and read the same.
 */
export function fileFacts(mine: SizeAndDate, other: SizeAndDate) {
  const alike =
    mine.size !== other.size && sizeWords(mine.size) === sizeWords(other.size);
  return [mine, other].map(({ size, modified }) => [
    `Saved ${dateWords(modified)}`,
    alike
      ? `${sizeWords(size)} (${NUMBER.format(size)} bytes)`
      : sizeWords(size),
  ]);
}

const seconds = (modified: string) => Math.floor(Date.parse(modified) / 1000);

/** Which is newer and which is bigger; *mine* and *other* name the two. */
export function compared(
  mine: SizeAndDate,
  theirs: SizeAndDate,
  names: { mine: string; other: string },
): string {
  const age = seconds(mine.modified) - seconds(theirs.modified);
  const weight = mine.size - theirs.size;
  const words = [
    age
      ? `${age > 0 ? names.mine : names.other} is newer`
      : "Both were saved at the same time",
    weight
      ? `${weight > 0 ? names.mine : names.other} is bigger`
      : "both are the same size",
  ].join(", ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}
