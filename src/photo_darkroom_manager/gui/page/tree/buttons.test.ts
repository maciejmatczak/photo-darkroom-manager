import { expect, test } from "vitest";

import type { FolderWithActions } from "$server/types";

import { rowButtons } from "./buttons";
import { countWords, darkroomTotals, filesToPublish } from "./folders";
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

  expect(tidy).toMatchObject({ state: "due", count: 12 });
  expect(tidy?.tooltip).toContain("Tidy 12 photos and videos");
  expect(tidy?.name).toBe("Tidy 2026-10-12 Walk, 12 photos and videos");
  expect(buttons.showroom[0]).toMatchObject({ state: "due", count: 9 });
  expect(buttons.showroom[0]?.tooltip).toContain("Publish 9 files");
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

test("publish counts every file in PUBLISH", () => {
  const batch = folder("A/2026/2026-01", "batch", {}, [
    folder("A/2026/2026-01/PUBLISH", "publish", {
      photos: 1,
      sidecars: 1,
      other: 1,
      files: 4,
    }),
  ]);

  expect(filesToPublish(batch)).toBe(4);
  expect(batch.total).toMatchObject({ photos: 0, files: 0 });
});

test("the photos' tooltip names the sidecars that come along", () => {
  const counts = { photos: 2, videos: 0, sidecars: 0, other: 0, files: 2 };

  expect(countWords(counts).photos).toBe("photos");
  expect(countWords({ ...counts, sidecars: 1 }).photos).toBe(
    "photos; 1 sidecar comes with the photos and videos",
  );
});

test("the totals add up the tree and the folders each filter keeps", () => {
  expect(darkroomTotals(sampleDarkroom)).toMatchObject({
    photos: 451,
    untidy: 12,
    toPublish: 14,
    biggestBatch: 376,
    matching: { untidy: 1, publish: 2, odd: 1 },
  });
});

test("a run elsewhere turns off what changes files, and says why", () => {
  const walk = find("Camera/2026/2026-10-12 Walk")!;
  const why = "Tidy is running";
  const buttons = rowButtons(walk, undefined, why).darkroom;

  const tidy = buttons.find((b) => b?.action === "tidy");
  expect(tidy).toMatchObject({ state: "faded", tooltip: why, count: 12 });
  const open = buttons.find((b) => b?.action === "open");
  expect(open?.state).toBe("outline");
  const cull = buttons.find((b) => b?.action === "cull");
  expect(cull?.state).toBe("outline");
});
