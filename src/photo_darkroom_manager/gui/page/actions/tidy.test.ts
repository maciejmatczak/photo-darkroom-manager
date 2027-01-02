import { expect, test } from "vitest";

import { sampleReport, samplePreview, sampleRun, WALK } from "./sample-run";
import { previewWords, resultWords } from "./tidy";

const clash = {
  kind: "photo" as const,
  files: [`${WALK}/a.xmp`, `${WALK}/a.jpg`],
  taken: [
    {
      file: `${WALK}/a.jpg`,
      target: `${WALK}/PHOTOS/a.jpg`,
      taken_by: `${WALK}/PHOTOS/A.JPG`,
      reason: "taken",
    },
  ],
};

test("the preview names the photos and their files, and the button too", () => {
  const words = previewWords(samplePreview({ videos: 3 }), "2026-10 Walk");

  expect(words.title).toBe("Tidy 2026-10 Walk?");
  expect(words.count).toBe("12 photos, 3 videos (31 files)");
  expect(words.start).toBe("Tidy 12 photos, 3 videos (31 files)");
  expect(words.nothing).toBeNull();
  expect(words.choices).toEqual([]);
});

test("a clash is a whole photo, with what is in the way", () => {
  const words = previewWords(samplePreview({ clashes: [clash] }), "Walk");

  expect(words.clashes?.title).toBe("1 photo or video has a name that is taken");
  expect(words.clashes?.items).toEqual([
    { names: ["a.xmp", "a.jpg"], why: ["PHOTOS/A.JPG is already there"] },
  ]);
  expect(words.choices.map((c) => c.value)).toEqual(["skip"]);
});

test("two files that want one name are said to", () => {
  const taken = [
    {
      file: `${WALK}/day/a.jpg`,
      target: `${WALK}/day/PHOTOS/a.jpg`,
      taken_by: `${WALK}/day/VIDEOS/a.jpg`,
      reason: "wanted twice",
    },
  ];
  const words = previewWords(
    samplePreview({ clashes: [{ ...clash, taken }] }),
    "Walk",
  );

  expect(words.clashes?.items[0].why).toEqual([
    "day/VIDEOS/a.jpg and day/a.jpg would both become day/PHOTOS/a.jpg",
  ]);
});

test.each([
  ["nothing untidy", [], "Nothing to tidy"],
  ["only clashes", [clash], "Nothing can be moved"],
])("%s: says so, with no main button", (_, clashes, begins) => {
  const words = previewWords(
    samplePreview({
      photos: 0,
      files: 0,
      needs_confirmation: false,
      clashes,
    }),
    "Walk",
  );

  expect(words.nothing?.startsWith(begins)).toBe(true);
  expect(words.start).toBeNull();
  expect(words.choices).toEqual([]);
});

const ended = (report: Parameters<typeof sampleReport>[0]) =>
  resultWords(
    sampleRun({ phase: "ended", outcome: "done", report: sampleReport(report) }),
  );

test("everything moved needs no result screen", () => {
  expect(ended({})).toMatchObject({
    clean: true,
    line: "12 photos tidied",
    lines: ["12 photos (31 files) moved into PHOTOS and VIDEOS."],
  });
});

test("a failed file is named with why", () => {
  const words = ended({
    files_moved: 29,
    failed: [
      { file: `${WALK}/b.jpg`, reason: "in use" },
      { file: `${WALK}/c.jpg`, reason: "in use" },
    ],
  });

  expect(words.clean).toBe(false);
  expect(words.line).toBe("Tidy of 2026-10 Walk: 2 files could not be moved");
  expect(words.lines).toContain(
    "2 files could not be moved and stayed where they were.",
  );
  expect(words.failed[0]).toEqual({ names: ["b.jpg"], why: ["in use"] });
});

test("a stopped run says what was not reached", () => {
  const words = ended({
    photos_moved: 2,
    files_moved: 2,
    not_reached: 29,
    outcome: "stopped",
  });

  expect(words.title).toBe("Stopped: 2 photos tidied");
  expect(words.lines).toContain(
    "29 files not reached, as you stopped it. Tidy again to finish.",
  );
});

test("skipped clashes are not clean", () => {
  expect(ended({ skipped: 1 }).lines).toContain(
    "1 photo or video left where it was: the name is taken.",
  );
  expect(ended({ skipped: 2 }).lines).toContain(
    "2 photos and videos left where they were: the names are taken.",
  );
});

test("a run that broke says so and does not invent a report", () => {
  const words = resultWords(
    sampleRun({
      phase: "ended",
      outcome: "failed",
      done: 3,
      error: { kind: "OSError", message: "the drive is gone", part: null },
    }),
  );

  expect(words.clean).toBe(false);
  expect(words.lines[0]).toBe("the drive is gone");
  expect(words.log).toBeNull();
});
