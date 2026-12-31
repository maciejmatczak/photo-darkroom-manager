import { expect, test } from "vitest";

import type { FolderWithActions } from "$server/types";

import { rowButtons } from "./buttons";
import { darkroomTotals } from "./folders";
import { folder, sampleDarkroom } from "./sample-darkroom";

const find = (
  path: string,
  from: FolderWithActions = sampleDarkroom,
): FolderWithActions | undefined =>
  from.path === path
    ? from
    : from.children.map((child) => find(path, child)).find(Boolean);

test("tidy and publish count the waiting files", () => {
  const buttons = rowButtons(find("Camera/2026/2026-10-12 Walk")!);
  const tidy = buttons.darkroom.find((b) => b?.action === "tidy");

  expect(tidy).toMatchObject({ state: "due", files: 12 });
  expect(buttons.showroom[0]).toMatchObject({ state: "due", files: 9 });
});

test("with nothing waiting they are faded and say why", () => {
  const buttons = rowButtons(find("Camera/2026/2026-09 Mountains")!);
  const tidy = buttons.darkroom.find((b) => b?.action === "tidy");

  expect(tidy?.state).toBe("faded");
  expect(tidy?.tooltip).toContain("Nothing to tidy");
  expect(buttons.showroom[0]?.tooltip).toContain("Nothing in PUBLISH");
});

test("a row has only what the server allows", () => {
  const bare = { ...folder("A/2026/2026-01", "batch"), actions: [] };

  expect(rowButtons(bare)).toEqual({
    darkroom: [],
    showroom: [],
    archive: [],
  });
});

test("without rename its place is kept", () => {
  const photos = find("Camera/2026/2026-10-12 Walk/PHOTOS")!;

  expect(rowButtons(photos).darkroom.map((b) => b?.action)).toEqual([
    "open",
    undefined,
    "tidy",
    "cull",
    "edit",
  ]);
});

test("the totals count files and the folders each filter keeps", () => {
  expect(darkroomTotals(sampleDarkroom)).toMatchObject({
    untidy: 12,
    toPublish: 14,
    biggestBatch: 376,
    matching: { untidy: 1, publish: 2, odd: 1 },
  });
});
