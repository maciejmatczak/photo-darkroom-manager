// The buttons of a folder's row: which the server allows, how each looks, and
// what its tooltip says.

import type { Action, FolderWithActions } from "$server/types";

import { batchOf, unreadWords } from "./folders";
import { areaButton, type OutsideArea } from "./showroom-and-archive";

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
  "add_device",
  "new_batch",
  "tidy",
  "publish",
  "archive",
]);

export interface RowButton {
  action: ButtonAction;
  /** The folder it works on. */
  path: string;
  label: string;
  /**
   * "outline" unless the button counts what waits; "looking" while the answer
   * that decides it is not there yet.
   */
  state: "outline" | "due" | "faded" | "looking";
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
 * The buttons of *folder*. Where that is a batch and a device's folder in one,
 * they work on the device's, except those that only a batch has.
 *
 * *lock* is why nothing that changes files may start now; empty when it may.
 */
export function rowButtons(folder: FolderWithActions, lock = ""): RowButtons {
  const batch = batchOf(folder);
  const unread = unreadWords(folder);
  const allowed = new Set(folder.actions);
  const batchAllows = new Set(batch?.actions);

  const button = (
    action: Action,
    label: string,
    options: {
      tooltip?: string;
      iconOnly?: boolean;
      waiting?: Waiting;
      on?: FolderWithActions;
    } = {},
  ): RowButton => {
    const { tooltip = label, iconOnly = false, waiting, on = folder } = options;
    const locked = !!lock && CHANGING.has(action);
    return {
      action,
      path: on.path,
      label,
      state: locked ? "faded" : (waiting?.state ?? "outline"),
      count: waiting?.count ?? 0,
      iconOnly,
      tooltip: locked ? lock : tooltip,
      name: waiting?.count
        ? `${label} ${on.title}, ${waiting.counted}`
        : `${label} ${on.title}`,
    };
  };

  const counting = (
    action: Action,
    label: string,
    count: number,
    words: (count: number) => string,
    none: string,
  ) => {
    const what = count
      ? `${label} ${words(count)}`
      : unread
        ? label
        : none;
    return button(action, label, {
      tooltip: unread ? `${what}. ${unread}` : what,
      // None known but not all known: usable, as the preview reads the disk.
      waiting:
        count || !unread
          ? { state: count ? "due" : "faded", count, counted: words(count) }
          : undefined,
    });
  };

  const opening = (
    action: "open_album" | "open_archive",
    area: OutsideArea,
    what: string,
    on = folder,
  ): RowButton => ({
    action,
    path: on.path,
    label: "Open",
    count: 0,
    iconOnly: true,
    name: `Open ${what} of ${on.title}`,
    ...areaButton(on, area),
  });

  const darkroom: Slot[] = [];
  if (allowed.has("open")) {
    darkroom.push(
      button("open", "Open", { tooltip: "Open folder", iconOnly: true }),
    );
  }
  if (batchAllows.has("rename")) {
    darkroom.push(button("rename", "Rename", { iconOnly: true, on: batch }));
  } else if (allowed.has("tidy")) {
    darkroom.push(null);
  }
  if (batchAllows.has("add_device")) {
    darkroom.push(
      button("add_device", "Add device", { iconOnly: true, on: batch }),
    );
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

  const showroom: Slot[] = [];
  if (allowed.has("publish")) {
    showroom.push(
      counting(
        "publish",
        "Publish",
        folder.to_publish,
        files,
        "Nothing in PUBLISH",
      ),
    );
  }
  const archive: Slot[] = [];
  if (allowed.has("archive")) archive.push(button("archive", "Archive"));
  // A batch's devices share its album, and each has a folder in the archive.
  if (batch && allowed.has("open")) {
    showroom.push(opening("open_album", "showroom", "album", batch));
  }
  const isArchived = folder.kind === "batch" || folder.kind === "device";
  if (isArchived && allowed.has("open")) {
    archive.push(opening("open_archive", "archive", "archive folder"));
  }

  return { darkroom, showroom, archive };
}
