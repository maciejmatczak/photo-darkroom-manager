import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { sampleDarkroom } from "$tree/sample-darkroom";
import type { TreeReply } from "$server/types";

import { ShownDarkroom } from "./shown-darkroom.svelte";
import { NEWS_WAIT_MS } from "./tree-news";

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

const reply = (known: Partial<TreeReply>): TreeReply => ({
  tree: sampleDarkroom,
  reading: false,
  problem: null,
  version: 1,
  ...known,
});

/** A server whose answers are given when the test says so. */
function server() {
  const asked: ((reply: TreeReply) => void)[] = [];
  const refreshed: string[] = [];
  return {
    asked,
    refreshed,
    readTree: () => new Promise<TreeReply>((answer) => asked.push(answer)),
    refresh: async (path: string) => void refreshed.push(path),
    async answer(known: Partial<TreeReply> = {}) {
      await vi.advanceTimersByTimeAsync(0);
      asked.shift()!(reply(known));
      await vi.advanceTimersByTimeAsync(0);
    },
  };
}

const another = () => ({ ...sampleDarkroom, children: [] });

test("the tree is replaced only by one of another version", async () => {
  const api = server();
  const shown = new ShownDarkroom(api);
  shown.take();
  await api.answer();
  const first = shown.tree;

  shown.take();
  await api.answer({ tree: another() });
  expect(shown.tree).toBe(first);

  shown.take();
  await api.answer({ tree: another(), version: 2 });
  expect(shown.tree?.children).toEqual([]);
});

test("it stays while nothing is known, with the problem told", async () => {
  const api = server();
  const shown = new ShownDarkroom(api);
  shown.take();
  await api.answer();

  shown.take();
  await api.answer({ tree: null, version: 2, problem: "no such folder" });

  expect(shown.tree).toEqual(sampleDarkroom);
  expect(shown.problem).toBe("no such folder");
});

test("each who takes gets an answer asked for after that", async () => {
  const api = server();
  const shown = new ShownDarkroom(api);
  const seen: number[] = [];
  shown.take(() => seen.push(1));
  await vi.advanceTimersByTimeAsync(0);
  shown.take(() => seen.push(2));
  shown.take(() => seen.push(3));
  expect(api.asked).toHaveLength(1);

  await api.answer();
  expect(seen).toEqual([1]);
  await api.answer({ version: 2 });

  expect(seen).toEqual([1, 2, 3]);
  expect(api.asked).toHaveLength(0);
});

test("a refresh is under way until the server says no reading is", async () => {
  const api = server();
  const shown = new ShownDarkroom(api);

  shown.refresh("2026/2026-10 Walk");
  expect(shown.reading).toBe(true);
  await api.answer({ reading: true });
  expect(shown.reading).toBe(true);
  expect(api.refreshed).toEqual(["2026/2026-10 Walk"]);

  shown.changed();
  await vi.advanceTimersByTimeAsync(NEWS_WAIT_MS);
  await api.answer({ version: 2 });

  expect(shown.reading).toBe(false);
});

test("an answer on its way when all is forgotten is not taken", async () => {
  const api = server();
  const shown = new ShownDarkroom(api);
  shown.take();
  await vi.advanceTimersByTimeAsync(0);

  shown.forget();
  await api.answer();

  expect(shown.tree).toBeUndefined();
});
