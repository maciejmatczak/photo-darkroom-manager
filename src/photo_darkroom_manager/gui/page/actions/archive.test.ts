import { expect, test } from "vitest";

import { previewWords, resultWords } from "./archive";
import { chosenWords } from "./changing";
import { sampleArchivePreview, sampleArchiveRun, WALK } from "./sample-run";

const words = (more: Parameters<typeof sampleArchivePreview>[0] = {}) =>
  previewWords(sampleArchivePreview(more), "2026-10 Walk");

const clash = { file: `${WALK}/a.jpg`, taken_by: "A:/a.jpg" };
const blocker = { archive_file: "A:/2026/2026-10 Walk", holds_back: 3 };

test("the preview names where to, and warns about PUBLISH", () => {
  const shown = words({ from_publish: 9 });

  expect(shown.to.detail).toBe("A:/2026/2026-10 Walk/Camera");
  expect(shown.start).toBe("Archive 150 files");
  expect(shown.warnings).toEqual([
    "PUBLISH still holds 9 files: they go to the archive, not to the showroom.",
  ]);
  expect(words().warnings).toEqual([]);
});

test("clashes and blockers stay behind, and there is no way to replace", () => {
  const shown = words({ clashes: [clash], blockers: [blocker] });

  expect(shown.choices.map((c) => c.value)).toEqual(["skip"]);
  expect(shown.choices[0].danger).toBeFalsy();
  expect(shown.clashes?.items[0].names).toEqual(["a.jpg"]);
  expect(shown.more?.[0].items[0].why).toEqual(["holds back 3 files"]);
});

test("with everything held back nothing can be started", () => {
  const shown = words({ files: 0, blockers: [blocker] });

  expect(chosenWords(shown, undefined)).toMatchObject({
    start: null,
    possible: false,
  });
  expect(shown.nothing).toMatch(/^Nothing can be archived/);
});

test("what stays of the batch is said before and after", () => {
  const before = previewWords(sampleArchivePreview(), "2026-10 Walk / Camera", ["Phone"]);
  expect(before.notes).toContain("Phone stays in the darkroom.");

  const after = resultWords(sampleArchiveRun(), ["Phone", "Drone", "Resolve"]);
  expect(after.line).toBe(
    "150 files archived. Phone, Drone and Resolve stayed in the darkroom",
  );
});

test("a clean run leads to the archive alone", () => {
  const shown = resultWords(sampleArchiveRun());

  expect(shown.line).toBe("150 files archived");
  expect(shown.opens.map((o) => o.action)).toEqual(["open_archive"]);
});

test("a run that left something says what and leads to both folders", () => {
  const shown = resultWords(
    sampleArchiveRun({
      archived: 4,
      not_reached: 2,
      stopped: "you stopped it",
      kept_folders: [`${WALK}/PHOTOS`],
    }),
  );

  expect(shown.title).toBe("Stopped: 4 files archived");
  expect(shown.line).toBe(
    "Archive of 2026-10 Walk: 2 files not reached, " +
      "1 empty folder could not be removed",
  );
  expect(shown.more?.[0].items[0].names).toEqual([`${WALK}/PHOTOS`]);
  expect(shown.opens).toHaveLength(2);
});

test("a whole batch names its devices and what has none", () => {
  const batch = "2026/2026-10 Walk";
  const left_alone = [
    { file: batch, reason: "1 file directly in the batch" },
    { file: `${batch}/PHOTOS`, reason: "belongs in a device's folder" },
  ];
  const shown = words({
    path: batch,
    devices: ["Camera", "Phone"],
    project_folders: ["Resolve"],
    left_alone,
  });

  expect(shown.notes).toEqual([
    "The folders Camera, Phone, Resolve move together.",
  ]);
  expect(shown.leftAlone.map((left) => left.names)).toEqual([
    ["In the batch itself"],
    ["PHOTOS"],
  ]);
  expect(
    resultWords(sampleArchiveRun({ path: batch, left_alone })).opens.map(
      (o) => o.action,
    ),
  ).toEqual(["open_archive", "open"]);
});
