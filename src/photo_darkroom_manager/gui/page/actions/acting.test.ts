import { expect, test, vi } from "vitest";

import { createActing, type Requests } from "./acting";

function requests(cull: (path: string) => Promise<unknown>): Requests {
  const nothing = async () => {};
  return {
    tidy: nothing,
    publish: nothing,
    archive: nothing,
    open: nothing,
    cull,
    edit: nothing,
    open_album: nothing,
    rename: nothing,
    new_batch: nothing,
    add_device: nothing,
    open_archive: nothing,
  };
}

test("a second click while a program is starting does not start it twice", async () => {
  let finish = () => {};
  const cull = vi.fn(() => new Promise<void>((done) => (finish = done)));
  const acting = createActing(requests(cull));

  const first = acting.run("A", "cull");
  await acting.run("A", "cull");

  expect(cull).toHaveBeenCalledTimes(1);
  expect(acting.busy("A", "cull")).toBe(true);
  finish();
  await first;
  expect(acting.busy("A", "cull")).toBe(false);
});

test("a message stays until dismissed or the next action there", async () => {
  const acting = createActing(
    requests(async () => {
      throw new Error("It broke.");
    }),
  );

  await acting.run("A", "cull");
  await acting.run("B", "open");

  expect(acting.problem("A", "cull")?.message).toBe("It broke.");
  expect(acting.problem("A", "open")).toBeUndefined();

  await acting.run("A", "open");
  expect(acting.problem("A", "cull")).toBeUndefined();

  await acting.run("A", "cull");
  acting.dismiss("A");
  expect(acting.problem("A", "cull")).toBeUndefined();
});
