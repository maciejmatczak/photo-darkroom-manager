import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Refused } from "$server/api";
import type {
  AreaLook,
  SaveSettingsReply,
  SettingsFormReply,
  SettingTexts,
  TextsChecked,
} from "$server/types";

import {
  PAUSE_MS,
  SettingsForm,
  type LookedAt,
} from "./settings-form.svelte";
import { heading, savedLine } from "./settings-words";

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

const TEXTS: SettingTexts = {
  darkroom: "/photos/dark",
  showroom: "/photos/show",
  archive: "/photos/arch",
  cull_command: "",
  edit_command: "",
  transfer: "builtin",
  devices: "",
};
const EMPTY: SettingTexts = {
  ...TEXTS,
  darkroom: "",
  showroom: "",
  archive: "",
};
const NOTHING_WRONG: TextsChecked = { problems: {}, warnings: {} };
const SAVED: SaveSettingsReply = {
  saved: true,
  problems: {},
  warnings: {},
  darkroom_changed: false,
  kept_copy: null,
};

const reply = (more: Partial<SettingsFormReply> = {}): SettingsFormReply => ({
  texts: TEXTS,
  checked: NOTHING_WRONG,
  stored: true,
  file: "/config/config.yaml",
  unreadable: null,
  can_choose_folder: true,
  setup: { ready: true, problems: {}, warnings: {} },
  ...more,
});

interface Question<T> {
  texts: SettingTexts;
  area?: LookedAt;
  signal: AbortSignal;
  answer(value: T): void;
}

/** A form whose questions are answered only when the test says so. */
function make(given: Partial<SettingsFormReply> = {}) {
  const checks: Question<TextsChecked>[] = [];
  const looks: Question<AreaLook>[] = [];
  const requests = {
    check: (texts: SettingTexts, signal: AbortSignal) =>
      new Promise<TextsChecked>((answer) =>
        checks.push({ texts, signal, answer }),
      ),
    look: (area: LookedAt, texts: SettingTexts, signal: AbortSignal) =>
      new Promise<AreaLook>((answer) =>
        looks.push({ area, texts, signal, answer }),
      ),
    save: vi.fn(async () => SAVED),
    chooseFolder: vi.fn(async () => ({ path: null as string | null })),
  };
  const events = { saved: vi.fn(), runFound: vi.fn() };
  const form = new SettingsForm(reply(given), requests, events);
  return { form, checks, looks, requests, events };
}

const paused = () => vi.advanceTimersByTimeAsync(PAUSE_MS);
const answered = () => vi.advanceTimersByTimeAsync(0);
const problem = (field: string, message: string): TextsChecked => ({
  problems: { [field]: message },
  warnings: {},
});

test("the last question wins", async () => {
  const { form, checks } = make();
  form.type("darkroom", "/a");
  await paused();
  form.type("darkroom", "/ab");
  await paused();

  checks[1].answer(NOTHING_WRONG);
  checks[0].answer(problem("darkroom", "old"));
  await answered();

  expect(form.problemOf("darkroom")).toBe("");
  expect(checks[0].signal.aborted).toBe(true);
});

test("typing asks once, after a pause", async () => {
  const { form, checks } = make();
  form.type("cull_command", "a");
  form.type("cull_command", "ab");
  expect(checks).toHaveLength(0);

  await paused();

  expect(checks).toHaveLength(1);
  expect(checks[0].texts.cull_command).toBe("ab");
});

test("an empty field left alone at the start waits for Save", async () => {
  const missing = problem("darkroom", "Enter it.");
  const { form, requests } = make({
    texts: EMPTY,
    stored: false,
    checked: missing,
  });
  expect(form.problemOf("darkroom")).toBe("");

  requests.save.mockResolvedValueOnce({
    ...SAVED,
    saved: false,
    problems: missing.problems,
  });
  const at = await form.save();

  expect(at).toBe("darkroom");
  expect(form.problemOf("darkroom")).toBe("Enter it.");
});

test("a field typed in and emptied says what is wrong", async () => {
  const { form, checks } = make({ texts: EMPTY, stored: false });
  form.type("showroom", "x");
  form.type("showroom", "");
  await paused();
  checks[0].answer(problem("showroom", "Enter it."));
  await answered();

  expect(form.problemOf("showroom")).toBe("Enter it.");
});

test("a stored file's empty field says so at once", () => {
  const { form } = make({
    texts: EMPTY,
    checked: problem("archive", "Enter it."),
  });

  expect(form.problemOf("archive")).toBe("Enter it.");
});

test("a late look at a folder is dropped once the text changed", async () => {
  const { form, looks } = make();
  expect(looks.map((look) => look.area)).toEqual(["showroom", "archive"]);

  form.type("showroom", "/elsewhere");
  looks[0].answer({ problem: null, warning: "Not there." });
  await answered();

  expect(form.warningOf("showroom")).toBe("");
  expect(looks[0].signal.aborted).toBe(true);
});

test("a look that takes long holds up no check and no save", async () => {
  const { form, checks, events } = make();
  form.type("cull_command", "x");
  await paused();
  checks[0].answer(NOTHING_WRONG);

  await form.save();

  expect(events.saved).toHaveBeenCalledOnce();
});

test("the warnings that remain go with the save", async () => {
  const { form, looks, events } = make();
  looks[1].answer({ problem: null, warning: "Not there." });
  await answered();
  expect(form.warningOf("archive")).toBe("Not there.");

  await form.save();

  expect(events.saved).toHaveBeenCalledWith(SAVED, { archive: "Not there." });
});

test("a link into the darkroom, once found, stops the save", async () => {
  const { form, looks, requests } = make();
  looks[0].answer({ problem: "This is linked.", warning: null });
  await answered();

  expect(await form.save()).toBe("showroom");
  expect(requests.save).not.toHaveBeenCalled();
});

test("only a difference from what is stored is a change", () => {
  const { form } = make();
  expect(form.changed).toBe(false);

  form.type("edit_command", "x");
  expect(form.changed).toBe(true);
  form.type("edit_command", "");
  expect(form.changed).toBe(false);
});

test("the built-in transfer is a change like any other", () => {
  const { form } = make({ texts: { ...TEXTS, transfer: "rclone" } });

  form.useBuiltinTransfer();

  expect(form.texts.transfer).toBe("builtin");
  expect(form.changed).toBe(true);
});

test("a cancelled folder dialog changes nothing", async () => {
  const { form, requests } = make();

  await form.choose("archive");
  expect(form.changed).toBe(false);

  requests.chooseFolder.mockResolvedValueOnce({ path: "/picked" });
  await form.choose("archive");
  expect(form.texts.archive).toBe("/picked");
});

test("a refused save keeps what was typed", async () => {
  const { form, requests, events } = make();
  form.type("cull_command", "typed");
  requests.save.mockRejectedValueOnce(
    new Refused({
      kind: "RunInProgress",
      message: "tidy is already running",
      part: null,
    }),
  );

  await form.save();

  expect(form.texts.cull_command).toBe("typed");
  expect(form.failure).toBe("Tidy is already running");
  expect(events.runFound).toHaveBeenCalled();
});

test("a file that cannot be written is said in a sentence", async () => {
  const { form, requests } = make();
  requests.save.mockRejectedValueOnce(
    new Refused({
      kind: "SettingsNotWritten",
      message: "the file is read-only",
      part: null,
    }),
  );

  await form.save();

  expect(form.failure).toContain("could not be written: the file is read-only");
});

test("the words of the heading and the saved line", () => {
  expect(heading(true, false)).toBe("Set up Darkroom");
  expect(heading(true, true)).toBe("The settings need fixing");
  expect(heading(false, true)).toBe("Settings");
  expect(savedLine({}, null)).toBe("Settings saved");
  expect(savedLine({ archive: "Not there." }, "/c/config.broken.yaml")).toBe(
    "Settings saved. The old file is kept as /c/config.broken.yaml. " +
      "1 warning: Archive: Not there.",
  );
});
