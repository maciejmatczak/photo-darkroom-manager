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
import { sampleDarkroom } from "./sample-darkroom";
import { areaButton, knownWhereabouts, LOOKING } from "./whereabouts";

const WALK = "2026/2026-10-12 Walk";
const yes: AreaFolder = { there: true, problem: null };
const no: AreaFolder = { there: false, problem: null };
const away: AreaFolder = {
  there: null,
  problem: "the showroom is not reachable: N:\\show",
};

const where = (album: AreaFolder, archive_folder: AreaFolder) =>
  knownWhereabouts([
    {
      path: WALK,
      album,
      archive_folder,
      devices: [{ path: `${WALK}/Camera`, archive_folder }],
    },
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

test("a batch's row opens both, a device's its own archive folder", () => {
  const [, batch, camera] = foldersDownTo(sampleDarkroom, `${WALK}/Camera`);
  const ofBatch = rowButtons(batch, where(yes, yes));
  const ofCamera = rowButtons(camera, where(yes, yes));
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
  const walk = foldersDownTo(sampleDarkroom, WALK).at(-1)!;
  const mountains = foldersDownTo(sampleDarkroom, "2026/2026-09 Mountains");

  expect(showroomLine(walk, where(no, no))).toBe("9 files in PUBLISH");
  expect(archiveLine(walk, where(no, no))).toBe(
    "PUBLISH still holds 9 files, not published yet",
  );
  expect(darkroomLine(mountains.at(-1)!)).toBe(
    "Nothing to tidy. 2 photos and videos are in no device's folder",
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
  const walk = foldersDownTo(sampleDarkroom, WALK).at(-1)!;

  expect(archiveLine(joinedWith(walk, "Phone")!, LOOKING)).toBe(
    "Moves Phone only. Camera stays",
  );
  expect(archiveLine(joinedWith(walk, "Camera")!, where(no, no))).toBe(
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
