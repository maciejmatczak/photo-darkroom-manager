import { expect, test } from "vitest";

import type { FolderWithActions } from "$server/types";

import { rowButtons } from "./buttons";
import {
  batchesOf,
  countWords,
  darkroomTotals,
  looseWords,
} from "./folders";
import { asSeenBy, folder, sampleDarkroom } from "./sample-darkroom";

const find = (
  path: string,
  from: FolderWithActions = sampleDarkroom,
): FolderWithActions | undefined =>
  from.path === path
    ? from
    : from.children.map((child) => find(path, child)).find(Boolean);

test("tidy and publish count the waiting files", () => {
  const buttons = rowButtons(find("2026/2026-10-12 Walk/Camera")!);
  const tidy = buttons.darkroom.find((b) => b?.action === "tidy");

  expect(tidy).toMatchObject({ state: "due", count: 12 });
  expect(tidy?.tooltip).toContain("Tidy 12 photos and videos");
  expect(tidy?.name).toBe("Tidy 2026-10-12 Walk / Camera, 12 photos and videos");
  expect(buttons.showroom[0]).toMatchObject({ state: "due", count: 9 });
  expect(buttons.showroom[0]?.tooltip).toContain("Publish 9 files");
});

test("with nothing waiting they are faded and say why", () => {
  const buttons = rowButtons(find("2026/2026-09 Mountains/Camera")!);
  const tidy = buttons.darkroom.find((b) => b?.action === "tidy");

  expect(tidy?.state).toBe("faded");
  expect(tidy?.tooltip).toContain("Nothing to tidy");
  expect(buttons.showroom[0]?.tooltip).toContain("Nothing in PUBLISH");
});

test("a row has only what the server allows", () => {
  const bare = { ...folder("2026/2026-01/A", "device"), actions: [] };

  expect(rowButtons(bare)).toEqual({
    darkroom: [],
    showroom: [],
    archive: [],
  });
});

test("without rename and add device their places are kept", () => {
  const photos = find("2026/2026-10-12 Walk/Camera/PHOTOS")!;

  expect(rowButtons(photos).darkroom.map((b) => b?.action)).toEqual([
    "open",
    undefined, undefined,
    "tidy",
    "cull",
    "edit",
  ]);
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
    photos: 471,
    untidy: 12,
    toPublish: 14,
    biggestBatch: 376,
    matching: { untidy: 1, publish: 2, odd: 1 },
  });
});

test("a run elsewhere turns off what changes files, and says why", () => {
  const walk = find("2026/2026-10-12 Walk/Camera")!;
  const why = "Tidy is running";
  const buttons = rowButtons(walk, why).darkroom;

  const tidy = buttons.find((b) => b?.action === "tidy");
  expect(tidy).toMatchObject({ state: "faded", tooltip: why, count: 12 });
  const open = buttons.find((b) => b?.action === "open");
  expect(open?.state).toBe("outline");
  const cull = buttons.find((b) => b?.action === "cull");
  expect(cull?.state).toBe("outline");
});

test("a batch has what works on all devices; cull and edit are a device's", () => {
  const actions = (path: string) =>
    rowButtons(find(path)!).darkroom.map((b) => b?.action);

  expect(actions("2026/2026-10-12 Walk")).toEqual([
    "open",
    "rename",
    "add_device",
    "tidy",
  ]);
  expect(actions("2026/2026-10-12 Walk/Phone")).toContain("cull");
});

test("a batch says what lies in no device's folder", () => {
  expect(looseWords(find("2026/2026-09 Mountains")!)).toBe(
    "2 photos and videos are in no device's folder",
  );
  expect(looseWords(find("2026/2026-10-12 Walk")!)).toBe("");
  expect(looseWords(find("2026/2026-10-12 Walk/Camera")!)).toBe("");
});

test("batches are listed newest first, with their devices", () => {
  expect(batchesOf(sampleDarkroom)).toEqual([
    {
      path: "2026/2026-10-12 Walk",
      name: "2026-10-12 Walk",
      devices: ["Camera", "Phone"],
    },
    {
      path: "2026/2026-09 Mountains",
      name: "2026-09 Mountains",
      devices: ["Camera"],
    },
    { path: "2026/2026-08 Lake", name: "2026-08 Lake", devices: ["Phone"] },
  ]);
});

test("a project folder is only opened and archived, and is no device", () => {
  const walk = "2026/2026-10 Walk";
  const resolve = folder(`${walk}/Resolve`, "project", { videos: 2 });
  const batch = folder(walk, "batch", {}, [
    folder(`${walk}/Camera`, "device"),
    resolve,
  ]);
  const { darkroom, showroom, archive } = rowButtons(resolve);

  expect(
    [...darkroom, ...showroom, ...archive].map((button) => button?.action),
  ).toEqual(["open", "archive"]);
  const year = folder("2026", "year", {}, [batch]);
  const [listed] = batchesOf(folder(".", "darkroom", {}, [year]));
  expect(listed.devices).toEqual(["Camera"]);
  expect(batch.total?.videos).toBe(2);
  expect(looseWords(batch)).toBe("");
});

const WALK = "2026/2026-10-12 Walk";

test("every button of a device's view works on its folder, but for the batch's own", () => {
  const row = asSeenBy(find(WALK)!, "Camera");
  const { darkroom, showroom, archive } = rowButtons(row);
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

const NOT_READ = {
  unread: [{ path: WALK, reason: "no permission" }],
  untidy_total: 0,
  to_publish: 0,
};

test("with nothing known to wait, but not all known, they show no number", () => {
  const batch = { ...find(WALK)!, ...NOT_READ };
  const { darkroom, showroom } = rowButtons(batch);
  const tidy = darkroom.find((b) => b?.action === "tidy")!;

  for (const button of [tidy, showroom[0]!]) {
    expect(button).toMatchObject({ state: "outline", count: 0 });
    expect(button.tooltip).toContain(`${WALK} cannot be read: no permission`);
    expect(button.tooltip).not.toContain("Nothing");
  }
});

test("what is known to wait is counted, though not all is known", () => {
  const batch = { ...find(WALK)!, unread: NOT_READ.unread };
  const tidy = rowButtons(batch).darkroom.find((b) => b?.action === "tidy");

  expect(tidy).toMatchObject({ state: "due", count: 12 });
  expect(tidy?.tooltip).toContain("cannot be read: no permission");
});
