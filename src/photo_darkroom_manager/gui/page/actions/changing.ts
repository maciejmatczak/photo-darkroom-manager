// What one changing action gives the shared flow: preview, run, result. The
// screens are handed these words and data; only an action's own module (like
// tidy.ts) knows what they are about.

import type { RunReply, RunState } from "$server/types";

/** One end of "from where to where". */
export interface End {
  title: string;
  detail: string;
}

export interface Ends {
  from: End;
  to: End;
}

/** Something listed with why: a clash, a failed file, a file left alone. */
export interface Listed {
  names: string[];
  why: string[];
}

export interface Choice {
  value: string;
  label: string;
}

export interface PreviewWords extends Ends {
  title: string;
  /** What would move, like "12 photos (31 files)"; `null` when nothing. */
  count: string | null;
  /** Why there is nothing to do; then there is no main button. */
  nothing: string | null;
  clashes: { title: string; items: Listed[] } | null;
  /** How clashes can be settled, the preselected one first. */
  choices: Choice[];
  leftAlone: Listed[];
  /** What the main button says; `null`: there is none. */
  start: string | null;
}

export interface Previewed {
  path: string;
  words: PreviewWords;
  /** Start what was previewed; *choice* settles the clashes. */
  start(choice: string): Promise<RunState>;
}

export interface ResultWords {
  title: string;
  /** What happened, one sentence each. */
  lines: string[];
  /** Everything was done: no result screen is needed. */
  clean: boolean;
  /** The line at the bottom: what was done, or what was not. */
  line: string;
  failed: Listed[];
  leftAlone: Listed[];
  /** Where the full record is, if one was written. */
  log: string | null;
}

export interface ChangingAction {
  key: RunReply["action"];
  /** "Tidy" */
  name: string;
  /** "Tidying" */
  doing: string;
  /** Ask what doing it to the folder would change; nothing changes. */
  preview(path: string, folderName: string): Promise<Previewed>;
  /** From where to where the run moves files. */
  ends(run: RunReply): Ends;
  result(run: RunReply): ResultWords;
}
