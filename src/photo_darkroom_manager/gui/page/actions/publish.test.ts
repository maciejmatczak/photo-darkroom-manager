import { expect, test } from "vitest";

import { chosenWords } from "./changing";
import { previewWords, resultWords } from "./publish";
import {
  sampleClash,
  samplePublishPreview,
  samplePublishRun,
  WALK,
} from "./sample-run";

const open = { mine: async () => {}, album: async () => {} };
const words = (
  more: Parameters<typeof samplePublishPreview>[0] = {},
  sharedWith: string[] = [],
) =>
  previewWords(samplePublishPreview(more), "2026-10 Walk", sharedWith, open);

test("the preview names the album, the count and who shares it", () => {
  const shown = words({ already_there: 2 }, ["Phone"]);

  expect(shown.to.detail).toBe("S:/2026/2026-10 Walk");
  expect(shown.start).toBe("Publish 10 files");
  expect(shown.notes).toEqual([
    "2 of them are already in the album: only your copies in PUBLISH " +
      "are removed.",
    "The album is shared with Phone.",
  ]);
  expect(shown.choices).toEqual([]);
});

test("replacing is never preselected, and its button names both numbers", () => {
  const shown = words({
    clashes: [sampleClash("a.jpg"), sampleClash("b.jpg")],
  });

  expect(chosenWords(shown, undefined)).toMatchObject({
    value: "skip",
    start: "Publish 8 files",
    count: "8 files",
    danger: false,
  });
  expect(chosenWords(shown, "replace")).toMatchObject({
    start: "Publish 8 files, replace 2",
    count: "10 files",
    danger: true,
  });
  expect(shown.choices[1].detail).toBe(
    "The 2 files that are in the album now are gone for good.",
  );
  expect(shown.pairs?.items[0].compared).toBe(
    "Yours is newer, Yours is bigger",
  );
});

test("with clashes alone there is nothing to start until replace", () => {
  const shown = words({ new: 0, clashes: [sampleClash()] });

  expect(chosenWords(shown, undefined)).toMatchObject({
    start: null,
    possible: true,
  });
  expect(chosenWords(shown, undefined).nothing).toMatch(/^Nothing would be/);
  expect(chosenWords(shown, "replace")).toMatchObject({
    start: "Replace 1 file",
    nothing: null,
  });
});

test("an empty PUBLISH offers nothing", () => {
  const shown = words({ new: 0, needs_confirmation: false });

  expect(chosenWords(shown, undefined)).toMatchObject({
    start: null,
    possible: false,
    nothing: "Nothing to publish: PUBLISH holds no files.",
  });
});

test("the result gives the report's numbers", () => {
  const clean = resultWords(samplePublishRun({ replaced: 2 }));

  expect(clean).toMatchObject({
    title: "8 files published, 2 replaced",
    line: "8 files published, 2 replaced",
    clean: true,
  });
  expect(clean.opens.map((o) => o.label)).toEqual([
    "Open album",
    "Open folder",
  ]);

  const partly = resultWords(
    samplePublishRun({
      published: 1,
      skipped: 2,
      not_reached: 3,
      stopped: "you stopped it",
      failed: [{ file: `${WALK}/PUBLISH/x.jpg`, reason: "it is open" }],
    }),
  );
  expect(partly.title).toBe("Stopped: 1 file published");
  expect(partly.clean).toBe(false);
  expect(partly.line).toBe(
    "Publish of 2026-10 Walk: 1 file could not be moved, " +
      "2 files left, name taken, 3 files not reached",
  );
  expect(partly.failed[0].names).toEqual(["PUBLISH/x.jpg"]);
});

test("a whole batch names its devices, and each file with its own", async () => {
  const batch = "2026/2026-10 Walk";
  const opened: string[] = [];
  const shown = previewWords(
    samplePublishPreview({
      path: batch,
      devices: ["Camera", "Phone"],
      clashes: [
        {
          ...sampleClash("a.jpg"),
          file: `${batch}/Phone/PUBLISH/a.jpg`,
          folder: `${batch}/Phone`,
        },
      ],
      left_alone: [{ file: `${batch}/Camera/PUBLISH/b.jpg`, reason: "twice" }],
    }),
    "2026-10 Walk",
    [],
    { ...open, mine: async (folder, name) => opened.push(folder, name) },
  );

  expect(shown.from.title).toBe("PUBLISH of Camera, Phone");
  expect(shown.pairs?.items[0].name).toBe("Phone/PUBLISH/a.jpg");
  expect(shown.leftAlone[0].names).toEqual(["Camera/PUBLISH/b.jpg"]);
  await shown.pairs?.items[0].sides[0].open();
  expect(opened).toEqual([`${batch}/Phone`, "a.jpg"]);
});
