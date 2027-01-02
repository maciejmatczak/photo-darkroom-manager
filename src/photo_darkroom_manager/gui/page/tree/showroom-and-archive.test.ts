import { expect, test } from "vitest";

import type { AreaFolder } from "$server/types";

import {
  archiveLine,
  besides,
  darkroomLine,
  foldersDownTo,
  showroomLine,
} from "./batch-page";
import { rowButtons } from "./buttons";
import { joinedWith } from "./device-view";
import { sampleDarkroom, withAreas } from "./sample-darkroom";
import { areaButton, isIn } from "./showroom-and-archive";

const WALK = "2026/2026-10-12 Walk";
const yes: AreaFolder = { there: true, problem: null };
const no: AreaFolder = { there: false, problem: null };
const away: AreaFolder = {
  there: null,
  problem: "the showroom is not reachable: N:\\show",
};

const where = (album: AreaFolder, archive_folder: AreaFolder) =>
  withAreas(sampleDarkroom, {
    [WALK]: { album, archive_folder },
    [`${WALK}/Camera`]: { archive_folder },
  });

const walkOf = (darkroom = sampleDarkroom) =>
  foldersDownTo(darkroom, WALK).at(-1)!;

test("each button follows its own area", () => {
  const walk = walkOf(where(yes, no));

  expect(areaButton(walk, "showroom")).toEqual({
    state: "outline",
    tooltip: "Open album",
  });
  expect(areaButton(walk, "archive")).toEqual({
    state: "faded",
    tooltip: "Nothing archived yet",
  });
});

test("not knowing is never said to be none", () => {
  expect(areaButton(walkOf(where(away, yes)), "showroom")).toEqual({
    state: "faded",
    tooltip: "The showroom is not reachable: N:\\show",
  });
  expect(areaButton(walkOf(), "showroom")).toEqual({
    state: "looking",
    tooltip: "Looking for the album…",
  });
  expect(areaButton(walkOf(), "archive").tooltip).toBe(
    "Looking in the archive…",
  );
  expect(isIn(walkOf(where(away, yes)), "showroom")).toBe(false);
});

test("a batch's row opens both, a device's its own archive folder", () => {
  const [, batch, camera] = foldersDownTo(where(yes, yes), `${WALK}/Camera`);
  const ofBatch = rowButtons(batch);
  const ofCamera = rowButtons(camera);
  const actions = (slots: (typeof ofBatch)["showroom"]) =>
    slots.map((b) => b?.action);

  expect(actions(ofBatch.showroom)).toEqual(["publish", "open_album"]);
  expect(actions(ofBatch.archive)).toEqual(["archive", "open_archive"]);
  expect(actions(ofCamera.showroom)).toEqual(["publish"]);
  expect(actions(ofCamera.archive)).toEqual(["archive", "open_archive"]);
  expect(ofBatch.showroom[1]).toMatchObject({
    tooltip: "Open album",
    name: "Open album of 2026-10-12 Walk",
  });
  expect(ofCamera.archive[1]).toMatchObject({
    state: "outline",
    name: "Open archive folder of 2026-10-12 Walk / Camera",
  });
});

test("the batch page's lines say what waits, and what has no device", () => {
  const known = where(no, no);
  const mountains = foldersDownTo(sampleDarkroom, "2026/2026-09 Mountains");

  expect(showroomLine(walkOf(known))).toBe("9 files in PUBLISH");
  expect(archiveLine(walkOf(known))).toBe(
    "PUBLISH still holds 9 files, not published yet",
  );
  expect(darkroomLine(mountains.at(-1)!)).toBe(
    "Nothing to tidy. 2 photos and videos are in no device's folder",
  );
});

test("the lines say why an area is not known", () => {
  expect(showroomLine(walkOf(where(away, no)))).toBe(
    "9 files in PUBLISH. The showroom is not reachable: N:\\show",
  );
});

test("what else is in a device's batch, also once the device is gone", () => {
  const phone = { devices: ["Phone"], projects: [] };
  const nothing = { devices: [], projects: [] };

  expect(besides(sampleDarkroom, `${WALK}/Camera`)).toEqual(phone);
  expect(besides(sampleDarkroom, `${WALK}/Drone`).devices).toEqual([
    "Camera",
    "Phone",
  ]);
  expect(besides(sampleDarkroom, WALK)).toEqual(nothing);
  expect(besides(sampleDarkroom, `${WALK}/Camera/PHOTOS`)).toEqual(nothing);
});

test("with one device shown, the archive line says what stays", () => {
  expect(archiveLine(joinedWith(walkOf(), "Phone")!)).toBe(
    "Moves Phone only. Camera stays",
  );
  expect(archiveLine(joinedWith(walkOf(where(no, no)), "Camera")!)).toBe(
    "Moves Camera only. Phone stays. " +
      "PUBLISH still holds 9 files, not published yet",
  );
});

test("the folders leading to a batch", () => {
  expect(foldersDownTo(sampleDarkroom, WALK).map((f) => f.name)).toEqual([
    "2026",
    "2026-10-12 Walk",
  ]);
  expect(foldersDownTo(sampleDarkroom, "2030")).toEqual([]);
});
