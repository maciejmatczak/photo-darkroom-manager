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

/** Keep what was chosen about a folder and those in it when it is renamed. */
export function movedChoices(
  choices: Map<string, boolean>,
  from: string,
  to: string,
) {
  const moved = [...choices].filter(
    ([path]) => path === from || path.startsWith(`${from}/`),
  );
  for (const [path] of moved) choices.delete(path);
  for (const [path, open] of moved) {
    choices.set(to + path.slice(from.length), open);
  }
}
