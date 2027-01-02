import { expect, test } from "vitest";

import { rowButtons } from "./buttons";
import { deviceView, devicesToView } from "./device-view";
import { darkroomTotals } from "./folders";
import { treeRows, type Filter } from "./rows";
import { folder, sampleDarkroom } from "./sample-darkroom";

const WALK = "2026/2026-10-12 Walk";

function rowsOf(device: string, filter: Filter | null = null, search = "") {
  return treeRows(deviceView(sampleDarkroom, device).darkroom, {
    criteria: { filter, search },
    reversed: false,
    choices: new Map(),
    closedWhileNarrowed: new Set(),
  });
}
const names = (...of: Parameters<typeof rowsOf>) =>
  rowsOf(...of).map((row) => row.folder.name);

test("without a device the darkroom is as it was read", () => {
  expect(deviceView(sampleDarkroom, null)).toEqual({
    darkroom: sampleDarkroom,
    found: 0,
    hidden: 0,
  });
});

test("a batch and its device are one row; other batches are hidden", () => {
  expect(names("Camera")).toEqual([
    "2026",
    "2026-09 Mountains",
    "2026-10-12 Walk",
    "holiday pics",
  ]);
  expect(deviceView(sampleDarkroom, "Camera")).toMatchObject({
    found: 2,
    hidden: 1,
  });
  expect(names("phone")).toEqual([
    "2026",
    "2026-08 Lake",
    "2026-10-12 Walk",
    "holiday pics",
  ]);
});

test("nothing of another device or project is anywhere in the view", () => {
  const batch = folder("2026/2026-10 Walk", "batch", { photos: 3 }, [
    folder("2026/2026-10 Walk/Camera", "device", { photos: 2, untidy: 2 }),
    folder("2026/2026-10 Walk/Phone", "device", { photos: 7, untidy: 7 }),
    folder("2026/2026-10 Walk/Resolve", "project", { videos: 5 }),
  ]);
  const darkroom = folder(".", "darkroom", {}, [
    folder("2026", "year", {}, [batch]),
    folder("2025", "year", {}, [folder("2025/2025-01", "batch")]),
  ]);

  const view = deviceView(darkroom, "Camera").darkroom;

  expect(view.children.map((year) => year.name)).toEqual(["2026"]);
  expect(view.children[0].children.map((row) => row.path)).toEqual([
    "2026/2026-10 Walk/Camera",
  ]);
  expect(view.children[0].total?.photos).toBe(2);
  expect(darkroomTotals(view)).toMatchObject({
    photos: 2,
    videos: 0,
    untidy: 2,
    biggestBatch: 2,
    matching: { untidy: 1, publish: 0, odd: 0 },
  });
});

test("every button of the joined row works on the device alone, but for the batch's own", () => {
  const row = rowsOf("Camera").find(({ folder }) => folder.path.includes("Walk"))!;
  const { darkroom, showroom, archive } = rowButtons(row.folder);
  const works = [...darkroom, ...showroom, ...archive].map((button) => [
    button?.action,
    button?.path,
  ]);

  expect(works).toEqual([
    ["open", `${WALK}/Camera`],
    ["rename", WALK],
    ["add_device", WALK],
    ["tidy", `${WALK}/Camera`],
    ["cull", `${WALK}/Camera`],
    ["edit", `${WALK}/Camera`],
    ["publish", `${WALK}/Camera`],
    ["open_album", WALK],
    ["archive", `${WALK}/Camera`],
    ["open_archive", `${WALK}/Camera`],
  ]);
  expect(archive[0]?.name).toBe("Archive 2026-10-12 Walk / Camera");
  expect(darkroom[1]?.name).toBe("Rename 2026-10-12 Walk");
});

test("the other filters and the search work on what is shown", () => {
  expect(names("Camera", "untidy")).toEqual(["2026", "2026-10-12 Walk"]);
  expect(names("Phone", "untidy")).toEqual([]);
  expect(names("Camera", "odd")).toEqual(["2026", "holiday pics"]);
  expect(names("Camera", null, "mount")).toEqual(["2026", "2026-09 Mountains"]);
  expect(names("Camera", null, "lake")).toEqual([]);
});

test("the devices to choose from are the known ones, then those found", () => {
  expect(devicesToView(sampleDarkroom, ["Drone", "camera"])).toEqual([
    "Drone",
    "camera",
    "Phone",
  ]);
});

test("the waiting files are those of the folders shown", () => {
  expect(sampleDarkroom.to_publish).toBe(14);
  expect(deviceView(sampleDarkroom, "Camera").darkroom.to_publish).toBe(9);
  expect(deviceView(sampleDarkroom, "Phone").darkroom.to_publish).toBe(5);
});
