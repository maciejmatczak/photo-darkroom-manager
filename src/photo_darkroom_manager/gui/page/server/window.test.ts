import { expect, test, vi } from "vitest";

import {
  CLOSING_EVENT,
  joinWindow,
  type Closing,
  type Page,
  type WindowFunctions,
} from "./window";

function functions(state: () => Closing = () => "no") {
  return {
    choose_folder: vi.fn(async (_text: string) => "/picked" as string | null),
    closing_state: vi.fn(async () => state()),
    answer_closing: vi.fn(async (): Promise<Closing> => "stopping"),
  } satisfies WindowFunctions;
}

function join(page: Page) {
  const told: Closing[] = [];
  const there = vi.fn();
  const appWindow = joinWindow(
    { there, closing: (state) => told.push(state) },
    page,
  );
  return { appWindow, there, told };
}

const ready = (page: Page, api: WindowFunctions) => {
  page.pywebview = { api };
  page.dispatchEvent(new Event("pywebviewready"));
};

const settle = () => new Promise((resolve) => setTimeout(resolve));

test("in a plain browser there is no window, and nothing is asked", async () => {
  const page: Page = new EventTarget();
  const { appWindow, there, told } = join(page);
  page.dispatchEvent(new Event(CLOSING_EVENT));
  await settle();

  expect(there).not.toHaveBeenCalled();
  expect(told).toEqual([]);
  await expect(appWindow.chooseFolder("")).rejects.toThrow("no window");
});

test("once the window is ready, its state is read", async () => {
  const page: Page = new EventTarget();
  const { there, told } = join(page);
  page.pywebview = { api: {} as WindowFunctions }; // not filled yet
  page.dispatchEvent(new Event("pywebviewready"));
  expect(there).not.toHaveBeenCalled();

  ready(page, functions(() => "asking"));
  await settle();

  expect(there).toHaveBeenCalledTimes(1);
  expect(told).toEqual(["asking"]);
});

test("a window that was ready before is found at once", async () => {
  const page: Page = new EventTarget();
  page.pywebview = { api: functions(() => "stopping") };

  const { there, told } = join(page);
  await settle();

  expect(there).toHaveBeenCalledTimes(1);
  expect(told).toEqual(["stopping"]);
});

test("the state is read again when the window says it changed", async () => {
  const page: Page = new EventTarget();
  const { appWindow, told } = join(page);
  let state: Closing = "no";
  ready(page, functions(() => state));
  await settle();

  state = "asking";
  page.dispatchEvent(new Event(CLOSING_EVENT));
  await settle();
  expect(told).toEqual(["no", "asking"]);

  appWindow.leave();
  page.dispatchEvent(new Event(CLOSING_EVENT));
  await settle();
  expect(told).toEqual(["no", "asking"]);
});

test("a late answer never follows a newer state", async () => {
  const page: Page = new EventTarget();
  const { appWindow, told } = join(page);
  let state: Closing = "asking";
  const api = functions(() => state);
  let answered!: (closing: Closing) => void;
  api.answer_closing.mockReturnValueOnce(
    new Promise<Closing>((resolve) => (answered = resolve)),
  );
  ready(page, api);
  await settle();

  const answer = appWindow.answerClosing("stop");
  await settle();
  state = "no"; // the window stayed open
  page.dispatchEvent(new Event(CLOSING_EVENT));
  await settle();
  answered("stopping");
  await answer;
  await settle();

  expect(api.answer_closing).toHaveBeenCalledWith("stop");
  expect(told).toEqual(["asking", "stopping", "no"]);
});

test("a folder is asked of the window", async () => {
  const page: Page = new EventTarget();
  const { appWindow } = join(page);
  const api = functions();
  ready(page, api);

  await expect(appWindow.chooseFolder("/start")).resolves.toBe("/picked");
  expect(api.choose_folder).toHaveBeenCalledWith("/start");
});
