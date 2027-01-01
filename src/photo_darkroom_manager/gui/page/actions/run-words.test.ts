import { expect, test } from "vitest";

import {
  announcement,
  closingQuestion,
  otherRunWords,
  progressWords,
  sinceWords,
} from "./run-words";
import type { RunReply } from "./changing";
import { sampleRun } from "./sample-run";

const run = (done: number, total: number, more: Partial<Omit<RunReply, "action" | "report">> = {}) =>
  sampleRun({ done, total, ...more });

test("progress names both numbers, and says when none is known yet", () => {
  expect(progressWords(157, 2000)).toBe("157 of 2,000 files");
  expect(progressWords(0, 1)).toBe("0 of 1 file");
  expect(progressWords(0, 0)).toBe("Looking at the files…");
});

test("a screen reader hears a sentence per quarter, not per file", () => {
  const heard = new Set(
    Array.from({ length: 1001 }, (_, done) =>
      announcement("Tidy", run(done, 1000)),
    ),
  );
  expect(heard.size).toBe(5);
  expect(announcement("Tidy", run(3, 8, { stopping: true }))).toBe(
    "Stopping after this file",
  );
});

test("closing asks with how far the run is", () => {
  expect(closingQuestion("Tidy", run(157, 600))).toBe(
    "Tidy is at 157 of 600. Stop after this file and close?",
  );
});

test("another program's run says what and since when", () => {
  const now = new Date(2026, 9, 12, 15, 0);
  const since = new Date(2026, 9, 12, 14, 2).toISOString();
  expect(otherRunWords({ action: "archive", since }, now)).toBe(
    "The CLI or another window is archiving since 14:02",
  );
  const before = new Date(2026, 9, 11, 14, 2).toISOString();
  expect(sinceWords(before, now)).toBe("11 Oct, 14:02");
});
