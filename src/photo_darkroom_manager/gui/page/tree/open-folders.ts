// Which folders are open. The user's choices are kept by path, apart from the
// tree, so a tree read again closes nothing.

import type { FolderKind, FolderWithActions } from "$server/types";

/** Open or closed, by path, for each folder the user has decided about. */
export type OpenChoices = Map<string, boolean>;

const OPEN_AT_FIRST: ReadonlySet<FolderKind> = new Set(["device", "year"]);

export function isOpen(
  choices: ReadonlyMap<string, boolean>,
  folder: FolderWithActions,
): boolean {
  return choices.get(folder.path) ?? OPEN_AT_FIRST.has(folder.kind);
}

/** Every folder that has something in it, below *darkroom*. */
export function foldersWithContent(
  darkroom: FolderWithActions,
): FolderWithActions[] {
  return darkroom.children.flatMap((folder) =>
    folder.children.length ? [folder, ...foldersWithContent(folder)] : [],
  );
}
