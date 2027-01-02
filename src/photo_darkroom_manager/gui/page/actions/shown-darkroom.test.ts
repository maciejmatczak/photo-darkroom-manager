import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { sampleDarkroom } from "$tree/sample-darkroom";
import { Refused, type TreeOf } from "$server/api";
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
  devices: [],
  found: 0,
  hidden: 0,
  ...known,
});

/** A server whose answers are given when the test says so. */
function server() {
  const asked: ((reply: TreeReply) => void)[] = [];
  const failing: ((error: Error) => void)[] = [];
  const requests: (TreeOf | undefined)[] = [];
  const refreshed: string[] = [];
  return {
    asked,
    requests,
    refreshed,
    readTree: (of?: TreeOf) =>
      new Promise<TreeReply>((answer, fail) => {
        requests.push(of);
        asked.push(answer);
        failing.push(fail);
      }),
    refresh: async (path: string) => void refreshed.push(path),
    async answer(known: Partial<TreeReply> = {}) {
      await vi.advanceTimersByTimeAsync(0);
      failing.shift();
      asked.shift()!(reply(known));
      await vi.advanceTimersByTimeAsync(0);
    },
    async refuse(error: Error) {
      await vi.advanceTimersByTimeAsync(0);
      asked.shift();
      failing.shift()!(error);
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

const DEVICES = ["Camera", "Phone"];
const of = (tree: string, known: Partial<TreeReply> = {}) => ({
  tree: { ...sampleDarkroom, name: tree },
  devices: DEVICES,
  ...known,
});

/** A page that shows all devices. */
async function showing() {
  const api = server();
  const shown = new ShownDarkroom(api);
  shown.take();
  await api.answer(of("all"));
  return { api, shown };
}

test("nothing is asked for before the main device is known", async () => {
  const api = server();
  const shown = new ShownDarkroom(api, { waitsForDevice: true });
  const seen: number[] = [];
  shown.take(() => seen.push(1));
  await vi.advanceTimersByTimeAsync(0);
  expect(api.requests).toEqual([]);

  shown.startWith("Camera");
  shown.take();
  await api.answer(of("camera", { found: 2, hidden: 1 }));

  expect(api.requests).toEqual([{ device: "Camera" }]);
  expect(shown.device).toBe("Camera");
  expect([shown.found, shown.hidden]).toEqual([2, 1]);
  expect(seen).toEqual([1]);
});

test("the old tree stays until the chosen device's is there", async () => {
  const { api, shown } = await showing();

  const chosen = shown.choose("Camera");
  await vi.advanceTimersByTimeAsync(0);
  expect([shown.tree?.name, shown.device]).toEqual(["all", null]);
  expect(shown.switchingTo).toBe("Camera");

  await api.answer(of("camera"));
  await chosen;

  expect([shown.tree?.name, shown.device]).toEqual(["camera", "Camera"]);
  expect(shown.switchingTo).toBeUndefined();
  expect(api.requests.at(-1)).toEqual({ device: "Camera" });
});

test("an answer for a device no longer chosen is never shown", async () => {
  const { api, shown } = await showing();
  shown.choose("Camera");
  await vi.advanceTimersByTimeAsync(0);

  shown.choose("Phone");
  await api.answer(of("camera"));
  expect([shown.tree?.name, shown.device]).toEqual(["all", null]);
  await api.answer(of("phone"));

  expect([shown.tree?.name, shown.device]).toEqual(["phone", "Phone"]);
});

test("with a device too, an answer of the same version is not taken", async () => {
  const { api, shown } = await showing();
  shown.choose("Camera");
  await api.answer(of("camera"));
  const first = shown.tree;

  shown.take();
  await api.answer(of("again"));

  expect(shown.tree).toBe(first);
  expect(api.requests.at(-1)).toEqual({ device: "Camera" });
});

test("a chosen device that is gone gives way to all of them", async () => {
  const { api, shown } = await showing();
  shown.choose("Camera");
  await api.answer(of("camera"));

  shown.take();
  await api.answer(of("empty", { devices: ["Phone"], version: 2 }));
  await api.answer(of("all", { devices: ["Phone"], version: 2 }));

  expect([shown.tree?.name, shown.device]).toEqual(["all", null]);
  expect(api.requests.at(-1)).toEqual({ device: null });
});

test("a watched batch is of all devices, and may be gone", async () => {
  const { api, shown } = await showing();
  const walk = "2026/2026-10-12 Walk";

  shown.watch(walk);
  await api.answer(of("all"));
  await api.answer({ tree: { ...sampleDarkroom, path: walk } });
  expect(api.requests.at(-1)).toEqual({ path: walk });
  expect(shown.batch?.folder?.path).toBe(walk);

  shown.take();
  await api.answer(of("all", { version: 2 }));
  await api.refuse(new Refused({ message: "gone", kind: "NoSuchFolder", part: null }));

  expect(shown.batch).toEqual({ path: walk, folder: null });
  expect(shown.problem).toBe("");
});
