// The words of new batch and rename, and what their dialogs start with.

import { expect, test } from "vitest";

import {
  answerOf as newAnswer,
  chosen,
  localDate,
  newBatchForm,
  startingFields,
} from "./new-batch";
import { answerOf as renameAnswer, fieldsOf } from "./rename";

/** For answers that are only read. */
const jobs = { carryOut: () => Promise.reject(new Error("not asked for")) };

const preview = {
  path: "2026/2026-11",
  new_batch: true,
  devices: ["Drone"],
  adds: ["Drone"],
  new_devices: ["Drone"],
  joins_settings: [],
  fingerprint: "f",
};

test("the date starts as today's, on this computer's clock", () => {
  expect(localDate(new Date(2027, 0, 1, 0, 30))).toBe("2027-01-01");
});

const now = new Date(2026, 10, 2);

test("the main device starts ticked, or the only one there is", () => {
  const ticked = (names: string[], main: string | null = null) =>
    startingFields({ names, main }, null, now).make;

  expect(ticked(["Camera", "Phone"], "Camera")).toEqual(["Camera"]);
  expect(ticked(["Camera"])).toEqual(["Camera"]);
  expect(ticked(["Camera", "Phone"])).toEqual([]);
  expect(ticked([])).toEqual([]);
});

const known = { names: ["Camera", "Phone"], main: "Camera" };
const forNew = { ...startingFields(known, null, now), other: " Drone " };
const forLake = { ...startingFields(known, "2026/2026-08 Lake", now) };

test("the devices asked for are those ticked and the one typed", () => {
  expect(chosen(forNew)).toEqual(["Camera", "Drone"]);
  expect(chosen({ ...forLake, add: ["Phone"] })).toEqual(["Phone"]);
});

test("a new device is said, so that a typing mistake is seen", () => {
  expect(newAnswer(preview, forNew, jobs).note).toBe("This makes a new device, Drone.");
  expect(newAnswer({ ...preview, new_devices: [] }, forNew, jobs).note).toBeNull();
  expect(newAnswer({ ...preview, joins_settings: ["Drone"] }, forNew, jobs).note).toBe(
    "Drone is added to your devices.",
  );
});

test("a name that is taken turns into adding devices, and says so first", () => {
  const there = { ...preview, new_batch: false, new_devices: [] };

  expect(newAnswer(there, forNew, jobs)).toMatchObject({
    title: "Add devices",
    button: "Add Drone",
    addsTo: "2026/2026-11",
    note: "This batch exists: Drone is added to it.",
    paths: [{ label: "Makes", path: "2026/2026-11/Drone" }],
    idle: null,
  });
  const both = newAnswer({ ...there, adds: ["Phone", "Drone"] }, forNew, jobs);
  expect(both.button).toBe("Add 2 devices");
  expect(both.note).toBe("This batch exists: Phone, Drone are added to it.");
  expect(newAnswer({ ...there, adds: [] }, forNew, jobs)).toMatchObject({
    note: null,
    button: "Add device",
    idle: "This batch has Drone already. Choose a device to add.",
  });
});

test("a batch chosen from the list needs no note that it exists", () => {
  const there = { ...preview, new_batch: false, new_devices: [] };
  expect(newAnswer(there, forLake, jobs).note).toBeNull();
});

test("without a batch or a device chosen there is nothing to ask", async () => {
  expect(
    (await newBatchForm(jobs).check({ ...forLake, batch: null, add: ["Phone"] })).idle,
  ).toBe("Choose the batch to add a device to.");
  expect((await newBatchForm(jobs).check(forLake)).idle).toBe(
    "Choose a device to add.",
  );
});

const renaming = {
  path: "2026/2026-10",
  new_path: "2026/2026-10",
  devices: ["Camera", "Phone"],
  date: "2026-10",
  title: null,
  unchanged: true,
  fingerprint: "f",
};

test("rename starts with the name as the core reads it", () => {
  expect(fieldsOf(renaming)).toEqual({
    devices: "Camera, Phone",
    date: "2026-10",
    title: "",
  });
});

test("the name it has is why the button does nothing", () => {
  expect(renameAnswer(renaming, fieldsOf(renaming), jobs).idle).toBe(
    "This is the name the batch has.",
  );
});

test("a rename says where the old name stays", () => {
  const renamed = { ...renaming, new_path: "2026/2026-10 Walk", unchanged: false };
  const fields = { ...fieldsOf(renaming), title: "Walk" };
  const note = (elsewhere: string[]) =>
    renameAnswer(renamed, fields, jobs, elsewhere).note;

  expect(note([])).toBeNull();
  expect(note(["showroom", "archive"])).toBe(
    "This batch is also in the showroom and the archive, and keeps its old " +
      "name there.",
  );
});
