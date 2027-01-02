// What one changing action gives the shared flow: preview, run, result. The
// screens are handed these words and data; only an action's own module (like
// tidy.ts) knows what they are about.

import type {
  ArchiveJob,
  JobReply,
  LeftAlone,
  PublishJob,
  StartJobRequest,
  TidyJob,
} from "$server/types";
import type { RowButton } from "$tree/buttons";

import { files } from "./run-words";

/** The job of a run that moves files, of whichever action. */
export type Run = TidyJob | PublishJob | ArchiveJob;
export type ActionKey = Run["kind"];

export const isRun = (job: JobReply): job is Run =>
  job.kind === "tidy" || job.kind === "publish" || job.kind === "archive";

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

/** Things listed under one heading. */
export interface ListedSection {
  title: string;
  items: Listed[];
}

/** One of two files held against each other. */
export interface Side {
  title: string;
  /** What is known about it, like its date and its size. */
  facts: string[];
  /** For screen readers: what the button opens. */
  openName: string;
  /** Show the file in another program. */
  open(): Promise<unknown>;
}

/** Two files that want one name, side by side. */
export interface Pair {
  name: string;
  /** How they differ, never which is better. */
  compared: string;
  sides: [Side, Side];
}

/**
 * One way to settle the clashes. What it leaves out is as the preview's own
 * words say.
 */
export interface Choice {
  value: string;
  label: string;
  /** What it means, said under it. */
  detail?: string;
  /** What is lost for good: the button looks different. */
  danger?: boolean;
  count?: string | null;
  start?: string | null;
  nothing?: string | null;
}

export interface PreviewWords extends Ends {
  title: string;
  /** What would move, like "12 photos (31 files)"; `null` when nothing. */
  count: string | null;
  /** Why there is nothing to do; then there is no main button. */
  nothing: string | null;
  clashes: ListedSection | null;
  /** Clashes shown with both files, instead of listed. */
  pairs?: { title: string; items: Pair[] };
  /** How clashes can be settled, the preselected one first. */
  choices: Choice[];
  /** Said about the files that go, before what is listed. */
  notes?: string[];
  /** Other things that stay behind. */
  more?: ListedSection[];
  leftAlone: Listed[];
  /** To be read before starting: said right above the button. */
  warnings?: string[];
  /** What the main button says; `null`: there is none. */
  start: string | null;
}

export interface Previewed {
  path: string;
  words: PreviewWords;
  /** The job that does what was previewed; *choice* settles the clashes. */
  start(choice: string): StartJobRequest;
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
  more?: ListedSection[];
  leftAlone: Listed[];
  /** Where the full record is, if one was written. */
  log: string | null;
  /** The folders the result leads to. */
  opens: Open[];
}

/** A folder the result can open. */
export interface Open {
  action: "open" | "open_album" | "open_archive";
  path: string;
  label: string;
}

export interface ChangingAction {
  key: ActionKey;
  /** "Tidy" */
  name: string;
  /** "Tidying" */
  doing: string;
  /** Ask what doing it to the folder would change; nothing changes. */
  preview(path: string, folderName: string): Promise<Previewed>;
  /** From where to where the run moves files. */
  ends(run: Run): Ends;
  result(run: Run): ResultWords;
}

/** What the preview says and offers once *picked* is chosen. */
export function chosenWords(words: PreviewWords, picked: string | undefined) {
  const choice =
    words.choices.find((c) => c.value === picked) ?? words.choices[0];
  const or = <T>(mine: T | undefined, theirs: T) =>
    mine === undefined ? theirs : mine;
  return {
    value: choice?.value ?? "stop",
    count: or(choice?.count, words.count),
    start: or(choice?.start, words.start),
    nothing: or(choice?.nothing, words.nothing),
    danger: !!choice?.danger,
    /** Whether anything could be started here, with whichever choice. */
    possible: !!words.start || words.choices.some((c) => c.start),
  };
}

/** The button that opens a folder of a result, of the folder *name*. */
export function openButton({ action, path, label }: Open, name: string): RowButton {
  return {
    action,
    path,
    label,
    state: "outline",
    count: 0,
    iconOnly: false,
    tooltip: label,
    name: `${label} of ${name}`,
  };
}

/** The result of a run that ended with an error and has no report. */
export function errorResult(
  action: string,
  run: Run,
): Omit<ResultWords, "opens"> {
  return {
    title: `${action} ended with an error`,
    lines: [
      run.error?.message ?? "Something went wrong.",
      `${run.done} of ${files(run.total)} were handled before that. ` +
        "Refresh shows what is there now.",
    ],
    clean: false,
    line: `${action} of ${run.name} ended with an error`,
    failed: [],
    leftAlone: [],
    log: null,
  };
}

/** A path of the darkroom, shortened to below *folder* when it is there. */
export const below = (folder: string, path: string) =>
  path.startsWith(`${folder}/`) ? path.slice(folder.length + 1) : path;

/** What an action on *folder* leaves alone; the folder itself is a batch. */
export const leftAlone = (folder: string, left: LeftAlone[]): Listed[] =>
  left.map(({ file, reason }) => ({
    names: [file === folder ? "In the batch itself" : below(folder, file)],
    why: [reason],
  }));
