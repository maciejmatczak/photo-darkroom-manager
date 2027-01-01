// The words of new batch and rename, and what their dialogs start with.

import { expect, test } from "vitest";

import { answerOf as newAnswer, localDate, startingFields } from "./new-batch";
import { answerOf as renameAnswer, fieldsOf } from "./rename";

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

test("only a lone device is chosen unasked", () => {
  const now = new Date(2026, 10, 2);

  expect(startingFields(["Camera"], now).device).toBe("Camera");
  expect(startingFields(["Camera", "Phone"], now).device).toBe("");
  expect(startingFields([], now).device).toBe("");
});

test("a new device is said, so that a typing mistake is seen", () => {
  const fields = { device: "Drone", date: "2026-11", title: "" };

  expect(newAnswer(preview, fields).note).toBe(
    "This makes a new device, Drone.",
  );
  expect(newAnswer({ ...preview, new_devices: [] }, fields).note).toBeNull();
  expect(newAnswer({ ...preview, joins_settings: ["Drone"] }, fields).note).toBe(
    "Drone is added to your devices.",
  );
});

test("a batch that exists gets the device, and the dialog says so first", () => {
  const fields = { device: "Drone", date: "2026-11", title: "" };
  const there = { ...preview, new_batch: false, new_devices: [] };

  expect(newAnswer(there, fields)).toMatchObject({
    note: "This batch exists: Drone is added to it.",
    paths: [{ label: "Makes", path: "2026/2026-11/Drone" }],
    idle: null,
  });
  expect(newAnswer({ ...there, adds: [] }, fields)).toMatchObject({
    note: null,
    idle: "This batch has Drone already.",
  });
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
    device: "Camera, Phone",
    date: "2026-10",
    title: "",
  });
});

test("the name it has is why the button does nothing", () => {
  expect(renameAnswer(renaming, fieldsOf(renaming)).idle).toBe(
    "This is the name the batch has.",
  );
});

test("a rename says where the old name stays", () => {
  const renamed = { ...renaming, new_path: "2026/2026-10 Walk", unchanged: false };
  const fields = { ...fieldsOf(renaming), title: "Walk" };
  const note = (elsewhere: string[]) =>
    renameAnswer(renamed, fields, elsewhere).note;

  expect(note([])).toBeNull();
  expect(note(["showroom", "archive"])).toBe(
    "This batch is also in the showroom and the archive, and keeps its old " +
      "name there.",
  );
});
