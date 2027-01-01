import { expect, test } from "vitest";

import type { AreaFolder } from "$server/types";

import { archiveLine, foldersDownTo, showroomLine } from "./batch-page";
import { rowButtons } from "./buttons";
import { sampleDarkroom } from "./sample-darkroom";
import { areaButton, knownWhereabouts, LOOKING } from "./whereabouts";

const WALK = "Camera/2026/2026-10-12 Walk";
const yes: AreaFolder = { there: true, problem: null };
const no: AreaFolder = { there: false, problem: null };
const away: AreaFolder = {
  there: null,
  problem: "the showroom is not reachable: N:\\show",
};

const where = (album: AreaFolder, archive_folder: AreaFolder) =>
  knownWhereabouts([
    { path: WALK, album, archive_folder, album_shared_with: ["Phone"] },
  ]);

test("each button follows its own area", () => {
  const known = where(yes, no);

  expect(areaButton(known, WALK, "showroom")).toEqual({
    state: "outline",
    tooltip: "Open album",
  });
  expect(areaButton(known, WALK, "archive")).toEqual({
    state: "faded",
    tooltip: "Nothing archived yet",
  });
});

test("not knowing is never said to be none", () => {
  expect(areaButton(where(away, yes), WALK, "showroom")).toEqual({
    state: "faded",
    tooltip: "The showroom is not reachable: N:\\show",
  });
  expect(areaButton(LOOKING, WALK, "showroom").state).toBe("looking");
  const failed = { state: "failed", reason: "The app did not answer." } as const;
  expect(areaButton(failed, WALK, "archive").tooltip).toBe(
    "The app did not answer.",
  );
});

test("a batch's row gets the two openings, and later buttons say so", () => {
  const walk = foldersDownTo(sampleDarkroom, WALK).at(-1)!;
  const buttons = rowButtons(walk, where(yes, yes));

  expect(buttons.showroom.map((b) => b?.action)).toEqual([
    "publish",
    "open_album",
  ]);
  expect(buttons.archive.map((b) => b?.action)).toEqual([
    "archive",
    "open_archive",
  ]);
  expect(buttons.showroom[1]).toMatchObject({
    works: true,
    tooltip: "Open album",
    name: "Open album of 2026-10-12 Walk",
  });
  expect(buttons.archive[0]).toMatchObject({
    works: false,
    tooltip: "Archive (not built yet)",
  });
});

test("the batch page's lines name the shared album and what waits", () => {
  const walk = foldersDownTo(sampleDarkroom, WALK).at(-1)!;

  expect(showroomLine(walk, where(no, no))).toBe(
    "9 files in PUBLISH, album shared with Phone",
  );
  expect(archiveLine(walk, where(no, no))).toBe(
    "PUBLISH still holds 9 files, not published yet",
  );
});

test("the folders leading to a batch", () => {
  expect(foldersDownTo(sampleDarkroom, WALK).map((f) => f.name)).toEqual([
    "Camera",
    "2026",
    "2026-10-12 Walk",
  ]);
  expect(foldersDownTo(sampleDarkroom, "Camera/2030")).toEqual([]);
});
