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

test("devices and years start open, batches closed", () => {
  expect(shown()).toEqual([
    "Camera",
    "2026",
    "2026-09 Mountains",
    "2026-10-12 Walk",
    "holiday pics",
    "Phone",
    "2026",
    "2026-08 Lake",
  ]);
});

test("the order can be reversed at every level", () => {
  expect(shown({ reversed: true }).slice(0, 4)).toEqual([
    "Phone",
    "2026",
    "2026-08 Lake",
    "Camera",
  ]);
});

test("the user's choices open and close folders", () => {
  const choices = new Map([
    ["Camera", false],
    ["Phone/2026/2026-08 Lake", true],
  ]);

  expect(shown({ choices })).toEqual([
    "Camera",
    "Phone",
    "2026",
    "2026-08 Lake",
    "PUBLISH",
  ]);
});

describe("narrowed", () => {
  test("a filter keeps matches and the folders above them", () => {
    const criteria = { filter: "publish", search: "" } as const;

    expect(shown({ criteria })).toEqual([
      "Camera",
      "2026",
      "2026-10-12 Walk",
      "Phone",
      "2026",
      "2026-08 Lake",
    ]);
  });

  test("a match inside a closed folder is shown", () => {
    const criteria = { filter: "odd", search: "" } as const;
    const choices = new Map([["Camera", false]]);

    expect(shown({ criteria, choices })).toEqual([
      "Camera",
      "2026",
      "holiday pics",
    ]);
  });

  test("a folder above a match can still be closed", () => {
    const criteria = { filter: "odd", search: "" } as const;
    const closedWhileNarrowed = new Set(["Camera"]);

    expect(shown({ criteria, closedWhileNarrowed })).toEqual(["Camera"]);
  });

  test("a search ignores case and works with a filter", () => {
    expect(shown({ criteria: { filter: null, search: "WALK" } })).toEqual([
      "Camera",
      "2026",
      "2026-10-12 Walk",
    ]);
    expect(shown({ criteria: { filter: "untidy", search: "lake" } })).toEqual(
      [],
    );
  });

  test("an open match shows its folders", () => {
    const criteria = { filter: null, search: "lake" };
    const choices = new Map([["Phone/2026/2026-08 Lake", true]]);

    expect(shown({ criteria, choices }).at(-1)).toBe("PUBLISH");
  });
});
