// The rows the tree shows, in order: which a filter and a search keep, how
// they are ordered, and what is open. Rows are hidden, never moved.

import type { FolderWithActions } from "$server/types";

import { filesToPublish } from "./folders";
import { isOpen } from "./open-folders";

export type Filter = "untidy" | "publish" | "odd";

export interface Criteria {
  filter: Filter | null;
  search: string;
}

export interface Row {
  folder: FolderWithActions;
  parent: FolderWithActions;
  /** 0 for a device. */
  depth: number;
  open: boolean;
  /** Above a match, so shown open for the filter or search. */
  aboveMatch: boolean;
}

const MATCHES: Record<Filter, (folder: FolderWithActions) => boolean> = {
  untidy: (folder) => folder.kind === "batch" && folder.untidy_total > 0,
  publish: (folder) => folder.kind === "batch" && filesToPublish(folder) > 0,
  odd: (folder) => folder.kind === "unrecognised",
};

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

  // A search finds what a filter does: batches and folders that are not one.
  const matches = (folder: FolderWithActions) =>
    (folder.kind === "batch" || folder.kind === "unrecognised") &&
    (criteria.filter === null || MATCHES[criteria.filter](folder)) &&
    folder.name.toLowerCase().includes(needle);

  // The folders above a match; a batch's own folders come with their batch.
  const aboveAMatch = new Set<FolderWithActions>();
  const holdsAMatch = (folder: FolderWithActions): boolean => {
    if (folder.kind === "batch") return false;
    let found = false;
    for (const child of folder.children) {
      // Both must run, to fill the set below matches too.
      const below = holdsAMatch(child);
      found = matches(child) || below || found;
    }
    if (found) aboveAMatch.add(folder);
    return found;
  };
  if (narrowed) holdsAMatch(darkroom);

  const rows: Row[] = [];
  const addChildren = (
    parent: FolderWithActions,
    depth: number,
    inMatchedBatch: boolean,
  ) => {
    const children = [...parent.children].sort((a, b) =>
      BY_NAME.compare(a.name, b.name),
    );
    if (reversed) children.reverse();

    for (const folder of children) {
      const above = aboveAMatch.has(folder);
      const matched = matches(folder);
      if (narrowed && !inMatchedBatch && !matched && !above) continue;

      const open = above
        ? !closedWhileNarrowed.has(folder.path)
        : isOpen(choices, folder);
      rows.push({ folder, parent, depth, open, aboveMatch: above });
      if (open) {
        addChildren(
          folder,
          depth + 1,
          inMatchedBatch || folder.kind === "batch",
        );
      }
    }
  };
  addChildren(darkroom, 0, false);
  return rows;
}
