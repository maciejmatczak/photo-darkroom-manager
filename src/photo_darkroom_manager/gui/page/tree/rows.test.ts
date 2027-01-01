import { describe, expect, test } from "vitest";

import { treeRows, type Criteria, type View } from "./rows";
import { sampleDarkroom } from "./sample-darkroom";

const EVERYTHING: Criteria = { filter: null, search: "" };

function shown(view: Partial<View> = {}): string[] {
  return treeRows(sampleDarkroom, {
    criteria: EVERYTHING,
    reversed: false,
    choices: new Map(),
    closedWhileNarrowed: new Set(),
    ...view,
  }).map((row) => row.folder.name);
}

test("years and batches start open, devices closed", () => {
  expect(shown()).toEqual([
    "2026",
    "2026-08 Lake",
    "Phone",
    "2026-09 Mountains",
    "Camera",
    "2026-10-12 Walk",
    "Camera",
    "Phone",
    "holiday pics",
  ]);
});

test("the order can be reversed at every level", () => {
  expect(shown({ reversed: true }).slice(0, 5)).toEqual([
    "2026",
    "holiday pics",
    "2026-10-12 Walk",
    "Phone",
    "Camera",
  ]);
});

test("the user's choices open and close folders", () => {
  const choices = new Map([
    ["2026/2026-10-12 Walk", false],
    ["2026/2026-09 Mountains", false],
    ["2026/2026-08 Lake/Phone", true],
  ]);

  expect(shown({ choices })).toEqual([
    "2026",
    "2026-08 Lake",
    "Phone",
    "PUBLISH",
    "2026-09 Mountains",
    "2026-10-12 Walk",
    "holiday pics",
  ]);
});

describe("narrowed", () => {
  test("a filter keeps the devices it finds and the folders above them", () => {
    const criteria = { filter: "publish", search: "" } as const;

    expect(shown({ criteria })).toEqual([
      "2026",
      "2026-08 Lake",
      "Phone",
      "2026-10-12 Walk",
      "Camera",
    ]);
  });

  test("a match inside a closed folder is shown", () => {
    const criteria = { filter: "odd", search: "" } as const;
    const choices = new Map([["2026", false]]);

    expect(shown({ criteria, choices })).toEqual(["2026", "holiday pics"]);
  });

  test("a folder above a match can still be closed", () => {
    const criteria = { filter: "odd", search: "" } as const;
    const closedWhileNarrowed = new Set(["2026"]);

    expect(shown({ criteria, closedWhileNarrowed })).toEqual(["2026"]);
  });

  test("a search ignores case, and a batch comes with its devices", () => {
    expect(shown({ criteria: { filter: null, search: "WALK" } })).toEqual([
      "2026",
      "2026-10-12 Walk",
      "Camera",
      "Phone",
    ]);
  });

  test("a search finds a device in every batch", () => {
    expect(shown({ criteria: { filter: null, search: "phone" } })).toEqual([
      "2026",
      "2026-08 Lake",
      "Phone",
      "2026-10-12 Walk",
      "Phone",
    ]);
  });

  test("with a filter, a search by batch keeps only the devices it finds", () => {
    expect(shown({ criteria: { filter: "untidy", search: "walk" } })).toEqual([
      "2026",
      "2026-10-12 Walk",
      "Camera",
    ]);
    expect(shown({ criteria: { filter: "untidy", search: "lake" } })).toEqual(
      [],
    );
  });

  test("an open match shows its folders", () => {
    const criteria = { filter: null, search: "lake" };
    const choices = new Map([["2026/2026-08 Lake/Phone", true]]);

    expect(shown({ criteria, choices }).at(-1)).toBe("PUBLISH");
  });
});
