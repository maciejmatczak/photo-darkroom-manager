// What the page says about any run, whatever it does. Nothing here knows an
// action; its words are handed in.

import type { RunGoingOnReply } from "$server/types";

import type { Run } from "./changing";

const NUMBER = new Intl.NumberFormat("en");

export const plural = (count: number, one: string, many = `${one}s`) =>
  `${NUMBER.format(count)} ${count === 1 ? one : many}`;

export const files = (count: number) => plural(count, "file");

export const progressWords = (done: number, total: number) =>
  total
    ? `${NUMBER.format(done)} of ${files(total)}`
    : "Looking at the files…";

/** How far a run is: a count, once it no longer checks the files. */
export const runProgress = (run: Run) =>
  run.phase === "checking"
    ? "Checking the files…"
    : progressWords(run.done, run.total);

/** While it checks there is no file to finish first. */
export const stopWords = (run: Run) =>
  run.phase === "checking"
    ? { stop: "Stop", stopping: "Stopping…" }
    : { stop: "Stop after this file", stopping: "Stopping after this file…" };

const STEP_PERCENT = 25;

/**
 * What a screen reader is told about a running run: a new sentence only at
 * each quarter and when stopping, so that thousands of files say little.
 */
export function announcement(name: string, run: Run): string {
  if (run.stopping) {
    return run.phase === "checking" ? "Stopping" : "Stopping after this file";
  }
  if (run.phase === "checking") return `${name}: checking the files`;
  if (!run.total) return `${name} started`;
  const percent = Math.floor((run.done * 100) / run.total);
  const quarter = percent - (percent % STEP_PERCENT);
  return quarter
    ? `${name}: ${quarter} percent of ${files(run.total)}`
    : `${name} started, ${files(run.total)}`;
}

export const closingQuestion = (name: string, run: Run) =>
  run.total
    ? `${name} is at ${NUMBER.format(run.done)} of ${NUMBER.format(run.total)}. ` +
      "Stop after this file and close?"
    : `${name} is starting. Stop it and close?`;

/** What a run by another program is doing, by the name the core gives it. */
const DOING: Record<string, string> = {
  tidy: "tidying",
  publish: "publishing",
  archive: "archiving",
  rename: "renaming",
  new_batch: "creating a batch",
  "settings change": "saving the settings",
};

/** "14:02", with the date when it was not today. */
export function sinceWords(since: string, now: Date): string {
  const started = new Date(since);
  const time = started.toLocaleTimeString("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
  });
  if (started.toDateString() === now.toDateString()) return time;
  const day = started.toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
  });
  return `${day}, ${time}`;
}

// The lock does not say which program holds it, only that it is not this one.
export const otherRunWords = (other: RunGoingOnReply, now: Date) =>
  `The CLI or another window is ${DOING[other.action] ?? "changing files"} ` +
  `since ${sinceWords(other.since, now)}`;
