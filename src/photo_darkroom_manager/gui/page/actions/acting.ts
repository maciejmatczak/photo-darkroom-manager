// The actions on folders that are under way, and what went wrong with the
// last one at each folder. One action is never started twice at a time, and
// a message stays until dismissed or the next action on that folder.

import { problemOf, type Problem } from "./problem-words";

/** The actions a button can ask the server for today. */
export type WorkingAction =
  | "rename"
  | "add_device"
  | "new_batch"
  | "tidy"
  | "publish"
  | "archive"
  | "open"
  | "cull"
  | "edit"
  | "open_album"
  | "open_archive";

export type Requests = Record<WorkingAction, (path: string) => Promise<unknown>>;

/** What a button needs to know and do; `path` is the folder's id. */
export interface Acting {
  busy(path: string, action: WorkingAction): boolean;
  /** What went wrong, if the last action at *path* was *action*. */
  problem(path: string, action: WorkingAction): Problem | undefined;
  run(path: string, action: WorkingAction): Promise<void>;
  dismiss(path: string): void;
}

export interface Failed extends Problem {
  action: WorkingAction;
}

const key = (path: string, action: WorkingAction) => `${action} ${path}`;

/** *failures* and *underWay* are handed in, so the page can watch them. */
export function createActing(
  requests: Requests,
  failures: Map<string, Failed> = new Map(),
  underWay: Set<string> = new Set(),
): Acting {
  return {
    busy: (path, action) => underWay.has(key(path, action)),
    problem(path, action) {
      const failed = failures.get(path);
      return failed?.action === action ? failed : undefined;
    },
    async run(path, action) {
      if (underWay.has(key(path, action))) return;
      underWay.add(key(path, action));
      failures.delete(path);
      try {
        await requests[action](path);
      } catch (error) {
        failures.set(path, { action, ...problemOf(error) });
      } finally {
        underWay.delete(key(path, action));
      }
    },
    dismiss(path) {
      failures.delete(path);
    },
  };
}
