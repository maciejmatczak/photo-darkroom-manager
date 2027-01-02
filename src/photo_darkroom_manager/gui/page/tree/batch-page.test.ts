import { expect, test } from "vitest";

import type { FolderWithActions } from "$server/types";

import { batchAt, batchEntry, besides, folderAt, hiddenOf } from "./batch-page";
import { darkroomTotals, unreadWords } from "./folders";
import { treeRows, type Filter } from "./rows";
import { asSeenBy, folder } from "./sample-darkroom";

const WALK = "2026/2026-10-12 Walk";
const LAKE = "2026/2026-08 Lake";

const walk = folder(WALK, "batch", {}, [
  folder(`${WALK}/Camera`, "device", { photos: 12, untidy: 12 }),
  folder(`${WALK}/Phone`, "device"),
  folder(`${WALK}/Resolve`, "project"),
]);
const mountains = folder("2026/2026-09 Mountains", "batch", {}, [
  folder("2026/2026-09 Mountains/Camera", "device"),
]);

/** The darkroom as the server gives it for the camera. */
const cameraView = folder(".", "darkroom", {}, [
  folder("2026", "year", {}, [
    asSeenBy(walk, "Camera"),
    asSeenBy(mountains, "Camera"),
    folder("2026/holiday pics", "unrecognised"),
  ]),
]);

const names = (filter: Filter | null = null, search = "") =>
  treeRows(cameraView, {
    criteria: { filter, search },
    reversed: false,
    choices: new Map(),
    closedWhileNarrowed: new Set(),
  }).map((row) => row.folder.batch?.name ?? row.folder.name);

test("a device's folder is listed, sorted and found by its batch's name", () => {
  expect(names()).toEqual([
    "2026",
    "2026-09 Mountains",
    "2026-10-12 Walk",
    "holiday pics",
  ]);
  expect(names("untidy")).toEqual(["2026", "2026-10-12 Walk"]);
  expect(names("odd")).toEqual(["2026", "holiday pics"]);
  expect(names(null, "mount")).toEqual(["2026", "2026-09 Mountains"]);
  expect(names(null, "lake")).toEqual([]);
});

test("a batch is found by its path, also where a folder stands for it", () => {
  expect(batchEntry(cameraView, WALK)?.path).toBe(`${WALK}/Camera`);
  expect(batchEntry(cameraView, LAKE)).toBeUndefined();
  expect(batchAt(cameraView, WALK)?.path).toBe(WALK);
  expect(folderAt(cameraView, WALK)?.path).toBe(WALK);
  expect(folderAt(cameraView, `${WALK}/Camera`)?.kind).toBe("device");
});

test("the totals are of the device's folders", () => {
  expect(darkroomTotals(cameraView)).toMatchObject({
    photos: 12,
    untidy: 12,
    biggestBatch: 12,
    matching: { untidy: 1, publish: 0, odd: 1 },
  });
});

test("what is hidden, and what else the batch has, can still be named", () => {
  expect(hiddenOf(batchEntry(cameraView, WALK)!)).toEqual([
    "Phone",
    "Resolve",
  ]);
  expect(besides(cameraView, `${WALK}/Camera`)).toEqual({
    devices: ["Phone"],
    projects: ["Resolve"],
  });
});

test("the words for what could not be read name a few folders", () => {
  const unread = ["a", "b", "c", "d", "e"].map((path) => ({
    path,
    reason: "no permission",
  }));
  const folders: FolderWithActions = { ...walk, unread };

  expect(unreadWords(walk)).toBe("");
  expect(unreadWords(folders)).toBe(
    "a cannot be read: no permission; b cannot be read: no permission; " +
      "c cannot be read: no permission; and 2 more",
  );
});
