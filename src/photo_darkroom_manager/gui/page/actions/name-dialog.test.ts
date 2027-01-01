import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Refused } from "$server/api";

import {
  NameDialog,
  PAUSE_MS,
  type Answer,
  type Fields,
  type NameForm,
} from "./name-dialog.svelte";

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

interface Given extends Fields {
  devices: string[];
}

const FIELDS: Given = { devices: ["Camera"], date: "2026-10", title: "" };

const refused = (kind: string, part: "date" | "title" | "device" | null) =>
  new Refused({ kind, message: "the title is wrong", part });

function answer(fields: Fields, more: Partial<Answer> = {}): Answer {
  return {
    paths: [{ label: "Makes", path: fields.title }],
    note: null,
    idle: null,
    run: vi.fn(async () => ({
      path: fields.title,
      from: null,
      line: () => "done",
    })),
    ...more,
  };
}

/** A dialog whose checks answer only when the test says so. */
function make(fields = FIELDS) {
  const asked: {
    fields: Fields;
    resolve(more?: Partial<Answer>): Answer;
    reject(error: Error): void;
  }[] = [];
  const form: NameForm<Given> = {
    title: "New batch",
    button: "Create batch",
    folderNotChanged: "The folder is held.",
    check: (given) =>
      new Promise((resolve, reject) =>
        asked.push({
          fields: given,
          resolve(more) {
            const made = answer(given, more);
            resolve(made);
            return made;
          },
          reject,
        }),
      ),
  };
  const events = { done: vi.fn(), changedOutside: vi.fn() };
  return { model: new NameDialog(form, fields, events), asked, events };
}

const settle = () => vi.advanceTimersByTimeAsync(0);
const pause = () => vi.advanceTimersByTimeAsync(PAUSE_MS);

test("the server is asked once typing pauses", async () => {
  const { model, asked } = make();

  model.type("title", "F");
  model.type("title", "Forest");
  await pause();

  expect(asked.map((a) => a.fields.title)).toEqual(["", "Forest"]);
});

test("a slow answer to older fields never replaces a newer one", async () => {
  const { model, asked } = make();
  model.type("title", "Old");
  await pause();
  model.type("title", "New");
  await pause();

  asked[2].resolve();
  asked[1].resolve();
  asked[0].resolve();
  await settle();

  expect(model.answer?.paths[0].path).toBe("New");
});

test("a press before the answer acts on the fields as they are", async () => {
  const { model, asked, events } = make();
  const first = asked[0].resolve();
  await settle();

  model.type("title", "Forest");
  const pressed = model.press();
  const second = model.press();
  await settle();
  const made = asked[1].resolve();
  await Promise.all([pressed, second]);

  expect(first.run).not.toHaveBeenCalled();
  expect(made.run).toHaveBeenCalledTimes(1);
  expect(events.done).toHaveBeenCalledTimes(1);
});

test("a note not shown yet is read first, then a second press does it", async () => {
  const { model, asked } = make();
  model.chooseDevices({ devices: ["Drone"] });

  const pressed = model.press();
  await settle();
  const made = asked[1].resolve({ note: "A new device." });
  await pressed;
  expect(made.run).not.toHaveBeenCalled();

  await model.press();
  expect(made.run).toHaveBeenCalledTimes(1);
});

test("a button with nothing to do does nothing", async () => {
  const { model, asked, events } = make();
  asked[0].resolve({ idle: "This is the name the batch has." });
  await settle();

  await model.press();

  expect(events.done).not.toHaveBeenCalled();
});

test("a reason is shown at its place, but not before the field was touched", async () => {
  const { model, asked } = make({ ...FIELDS, devices: [] });
  asked[0].reject(refused("InvalidName", "device"));
  await settle();
  expect(model.reasonAt("device")).toBe("");

  await model.press();

  expect(model.reasonAt("device")).toBe("The title is wrong");
  expect(model.reasonAt("date")).toBe("");
});

test("a taken name is shown at the path", async () => {
  const { model, asked } = make();
  asked[0].reject(refused("NameTaken", null));
  await settle();

  expect(model.reasonAt("path")).toBe("The title is wrong");
});

test("a refusal when doing it is said, and what was typed is kept", async () => {
  const { model, asked, events } = make();
  model.type("title", "Forest");
  await pause();
  asked[1].resolve({
    run: async () => {
      throw refused("PlanChanged", null);
    },
  });
  await settle();

  const pressed = model.press();
  await settle();
  asked[2].resolve();
  await pressed;

  expect(model.failure).toContain("changed while this was open");
  expect(model.fields.title).toBe("Forest");
  expect(events.changedOutside).toHaveBeenCalled();
});

test("a folder the system keeps is said in the action's words", async () => {
  const { model, asked } = make();
  asked[0].resolve({
    run: async () => {
      throw refused("FolderNotChanged", null);
    },
  });
  await settle();

  await model.press();

  expect(model.failure).toBe("The folder is held.");
});

test("a closed dialog takes in no answer", async () => {
  const { model, asked } = make();

  model.close();
  asked[0].resolve();
  await settle();

  expect(model.answer).toBeUndefined();
});
