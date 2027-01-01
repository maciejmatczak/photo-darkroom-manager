// The words of new batch and rename, and what their dialogs start with.

import { expect, test } from "vitest";

import { answerOf as newAnswer, localDate, startingFields } from "./new-batch";
import { answerOf as renameAnswer, fieldsOf } from "./rename";

const preview = {
  path: "Drone/2026/2026-11",
  device: "Drone",
  new_device: true,
  fingerprint: "f",
};

test("the date starts as today's, on this computer's clock", () => {
  expect(localDate(new Date(2027, 0, 1, 0, 30))).toBe("2027-01-01");
});

test("only a lone device is chosen unasked", () => {
  const now = new Date(2026, 10, 2);

  expect(startingFields(["Camera"], undefined, now).device).toBe("Camera");
  expect(startingFields(["Camera", "Phone"], undefined, now).device).toBe("");
  expect(startingFields(["Camera", "Phone"], "Phone", now).device).toBe("Phone");
  expect(startingFields([], undefined, now).device).toBe("");
});

test("a new device is said, so that a typing mistake is seen", () => {
  const fields = { device: "Drone", date: "2026-11", title: "" };

  expect(newAnswer(preview, fields).note).toBe(
    "This makes a new device, Drone.",
  );
  expect(newAnswer({ ...preview, new_device: false }, fields).note).toBeNull();
});

const renaming = {
  path: "Camera/2026/2026-10",
  new_path: "Camera/2026/2026-10",
  device: "Camera",
  date: "2026-10",
  title: null,
  unchanged: true,
  fingerprint: "f",
};

test("rename starts with the name as the core reads it", () => {
  expect(fieldsOf(renaming)).toEqual({
    device: "Camera",
    date: "2026-10",
    title: "",
  });
});

test("the name it has is why the button does nothing", () => {
  expect(renameAnswer(renaming, fieldsOf(renaming)).idle).toBe(
    "This is the name the batch has.",
  );
});
