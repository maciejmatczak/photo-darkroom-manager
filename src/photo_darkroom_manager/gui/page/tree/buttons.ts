// The buttons of a folder's row: which the server allows, how each looks, and
// what its tooltip says.

import type { Action, FolderWithActions } from "$server/types";

import { filesToPublish } from "./folders";

// Remove with the step that builds the last of the actions (B2 to B6).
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

export interface RowButton {
  action: Action;
  label: string;
  /** "outline" unless the button counts what waits. */
  state: "outline" | "due" | "faded";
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

export function rowButtons(folder: FolderWithActions): RowButtons {
  const allowed = new Set(folder.actions);

  const button = (
    action: Action,
    label: string,
    options: { tooltip?: string; iconOnly?: boolean; waiting?: Waiting } = {},
  ): RowButton => {
    const { tooltip = label, iconOnly = false, waiting } = options;
    return {
      action,
      label,
      state: waiting?.state ?? "outline",
      count: waiting?.count ?? 0,
      iconOnly,
      tooltip: notBuilt(tooltip),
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

  return {
    darkroom,
    showroom: allowed.has("publish")
      ? [
          counting(
            "publish",
            "Publish",
            filesToPublish(folder),
            files,
            "Nothing in PUBLISH",
          ),
        ]
      : [],
    archive: allowed.has("archive") ? [button("archive", "Archive")] : [],
  };
}
