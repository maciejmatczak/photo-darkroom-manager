// The rows the tree shows, in order: which a filter and a search keep, how
// they are ordered, and what is open. Rows are hidden, never moved. Work waits
// in a device's folder, so that is what a filter for it finds.

import type { FolderKind, FolderWithActions } from "$server/types";

import { shownName } from "./folders";
import { isOpen } from "./open-folders";

export type Filter = "untidy" | "publish" | "odd";

export interface Criteria {
  filter: Filter | null;
  search: string;
}

export interface Row {
  folder: FolderWithActions;
  parent: FolderWithActions;
  /** 0 for a year. */
  depth: number;
  open: boolean;
  /** Above a match, so shown open for the filter or search. */
  aboveMatch: boolean;
}

const MATCHES: Record<Filter, (folder: FolderWithActions) => boolean> = {
  untidy: (folder) => folder.kind === "device" && folder.untidy_total > 0,
  publish: (folder) => folder.kind === "device" && folder.to_publish > 0,
  odd: (folder) => folder.kind === "unrecognised",
};

const FOUND_BY_SEARCH: ReadonlySet<FolderKind> = new Set<FolderKind>([
  "batch",
  "device",
  "project",
  "unrecognised",
]);

const BY_NAME = new Intl.Collator("en", { numeric: true, sensitivity: "base" });

export const isNarrowed = ({ filter, search }: Criteria): boolean =>
  filter !== null || search.trim() !== "";

export interface View {
  criteria: Criteria;
  reversed: boolean;
  /** The user's choices of open folders. */
  choices: ReadonlyMap<string, boolean>;
  /**
   * While a filter or search is on, the folders above a match are shown open,
   * whatever the user's choices, except those closed since it was set.
   */
  closedWhileNarrowed: ReadonlySet<string>;
}

export function treeRows(darkroom: FolderWithActions, view: View): Row[] {
  const { criteria, reversed, choices, closedWhileNarrowed } = view;
  const narrowed = isNarrowed(criteria);
  const needle = criteria.search.trim().toLowerCase();

  const named = (folder: FolderWithActions) =>
    shownName(folder).toLowerCase().includes(needle);
  // A search finds batches and all that is in one. A device is
  // also found by its batch's name, as a filter may keep only some of them.
  const matches = (folder: FolderWithActions, inNamedBatch: boolean) =>
    (criteria.filter === null
      ? FOUND_BY_SEARCH.has(folder.kind)
      : MATCHES[criteria.filter](folder)) &&
    (inNamedBatch || named(folder));

  // The matches, and the folders above one; what is in a match comes with it.
  const matched = new Set<FolderWithActions>();
  const aboveAMatch = new Set<FolderWithActions>();
  const lookIn = (folder: FolderWithActions, inNamedBatch: boolean): boolean => {
    let found = false;
    for (const child of folder.children) {
      if (matches(child, inNamedBatch)) {
        matched.add(child);
        found = true;
      } else if (child.kind !== "device") {
        const inNamed = child.kind === "batch" && named(child);
        found = lookIn(child, inNamed) || found;
      }
    }
    if (found) aboveAMatch.add(folder);
    return found;
  };
  if (narrowed) lookIn(darkroom, false);

  const rows: Row[] = [];
  const addChildren = (
    parent: FolderWithActions,
    depth: number,
    inAMatch: boolean,
  ) => {
    const children = [...parent.children].sort((a, b) =>
      BY_NAME.compare(shownName(a), shownName(b)),
    );
    if (reversed) children.reverse();

    for (const folder of children) {
      const above = aboveAMatch.has(folder);
      const shownWhole = inAMatch || matched.has(folder);
      if (narrowed && !shownWhole && !above) continue;

      const open = above
        ? !closedWhileNarrowed.has(folder.path)
        : isOpen(choices, folder);
      rows.push({ folder, parent, depth, open, aboveMatch: above });
      if (open) addChildren(folder, depth + 1, shownWhole);
    }
  };
  addChildren(darkroom, 0, false);
  return rows;
}
