// The buttons of a folder's row: which the server allows, how each looks, and
// what its tooltip says.

import type { WorkingAction } from "$actions/acting";
import type { Action, FolderWithActions } from "$server/types";

import { filesToPublish } from "./folders";
import {
  areaButton,
  LOOKING,
  type OutsideArea,
  type Whereabouts,
} from "./whereabouts";

// Remove with the step that builds the last of the actions (B5 and B6).
const NOT_BUILT = " (not built yet)";

export const notBuilt = (tooltip: string): string => tooltip + NOT_BUILT;

/** What an action that counts shows about what waits for it. */
export interface Waiting {
  /** Filled: something waits. Faded: nothing to do. */
  state: "due" | "faded";
  count: number;
  /** The count with what it counts, like "3 files". */
  counted: string;
}

export type ButtonAction = Action | "open_album" | "open_archive";

/** The actions that change files; one run at a time may. */
const CHANGING: ReadonlySet<ButtonAction> = new Set<ButtonAction>([
  "rename",
  "new_batch",
  "tidy",
  "publish",
  "archive",
]);

const WORKING: ReadonlySet<ButtonAction> = new Set<WorkingAction>([
  "tidy",
  "publish",
  "archive",
  "open",
  "cull",
  "edit",
  "open_album",
  "open_archive",
]);

export interface RowButton {
  action: ButtonAction;
  label: string;
  /**
   * "outline" unless the button counts what waits; "looking" while the answer
   * that decides it is not there yet.
   */
  state: "outline" | "due" | "faded" | "looking";
  /** Whether a click does anything; the others come in later steps. */
  works: boolean;
  count: number;
  iconOnly: boolean;
  tooltip: string;
  /** For screen readers: the action and the folder it works on. */
  name: string;
}

/** A place in a column; `null` keeps the buttons of other rows aligned. */
export type Slot = RowButton | null;

export interface RowButtons {
  darkroom: Slot[];
  showroom: Slot[];
  archive: Slot[];
}

const files = (count: number) => `${count} ${count === 1 ? "file" : "files"}`;
const photosAndVideos = (count: number) =>
  count === 1 ? "1 photo or video" : `${count} photos and videos`;

/**
 * *lock* is why nothing that changes files may start now; empty when it may.
 */
export function rowButtons(
  folder: FolderWithActions,
  whereabouts: Whereabouts = LOOKING,
  lock = "",
): RowButtons {
  const allowed = new Set(folder.actions);

  const button = (
    action: Action,
    label: string,
    options: { tooltip?: string; iconOnly?: boolean; waiting?: Waiting } = {},
  ): RowButton => {
    const { tooltip = label, iconOnly = false, waiting } = options;
    const works = WORKING.has(action);
    const locked = !!lock && works && CHANGING.has(action);
    return {
      action,
      label,
      state: locked ? "faded" : (waiting?.state ?? "outline"),
      works,
      count: waiting?.count ?? 0,
      iconOnly,
      tooltip: locked ? lock : works ? tooltip : notBuilt(tooltip),
      name: waiting?.count
        ? `${label} ${folder.name}, ${waiting.counted}`
        : `${label} ${folder.name}`,
    };
  };

  const counting = (
    action: Action,
    label: string,
    count: number,
    words: (count: number) => string,
    none: string,
  ) =>
    button(action, label, {
      tooltip: count ? `${label} ${words(count)}` : none,
      waiting: {
        state: count ? "due" : "faded",
        count,
        counted: words(count),
      },
    });

  const opening = (
    action: "open_album" | "open_archive",
    area: OutsideArea,
    what: string,
  ): RowButton => ({
    action,
    label: "Open",
    works: true,
    count: 0,
    iconOnly: true,
    name: `Open ${what} of ${folder.name}`,
    ...areaButton(whereabouts, folder.path, area),
  });

  const darkroom: Slot[] = [];
  if (allowed.has("open")) {
    darkroom.push(
      button("open", "Open", { tooltip: "Open folder", iconOnly: true }),
    );
  }
  if (allowed.has("rename")) {
    darkroom.push(button("rename", "Rename", { iconOnly: true }));
  } else if (allowed.has("tidy")) {
    darkroom.push(null);
  }
  if (allowed.has("tidy")) {
    darkroom.push(
      counting(
        "tidy",
        "Tidy",
        folder.untidy_total,
        photosAndVideos,
        "Nothing to tidy",
      ),
    );
  }
  if (allowed.has("cull")) darkroom.push(button("cull", "Cull"));
  if (allowed.has("edit")) darkroom.push(button("edit", "Edit"));
  if (allowed.has("new_batch")) {
    darkroom.push(button("new_batch", "New batch"));
  }

  const showroom: Slot[] = [];
  if (allowed.has("publish")) {
    showroom.push(
      counting(
        "publish",
        "Publish",
        filesToPublish(folder),
        files,
        "Nothing in PUBLISH",
      ),
    );
  }
  const archive: Slot[] = [];
  if (allowed.has("archive")) archive.push(button("archive", "Archive"));
  // Only a batch has a place of its own in the other areas.
  if (folder.kind === "batch" && allowed.has("open")) {
    showroom.push(opening("open_album", "showroom", "album"));
    archive.push(opening("open_archive", "archive", "archive folder"));
  }

  return { darkroom, showroom, archive };
}
