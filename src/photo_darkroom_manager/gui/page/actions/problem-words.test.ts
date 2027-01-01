import { expect, test } from "vitest";

import { ProgramFailed, Refused } from "$server/api";

import { problemOf } from "./problem-words";

const failed = (reply: Partial<ConstructorParameters<typeof ProgramFailed>[0]>) =>
  problemOf(
    new ProgramFailed({
      message: "Could not start command",
      detail: null,
      program: null,
      exit_code: null,
      ...reply,
    }),
  );

test("a no says that nothing was done, and why", () => {
  const refused = new Refused({ kind: "NoSuchFolder", message: "no such folder: A", part: null });

  expect(problemOf(refused)).toEqual({
    title: "Nothing was done",
    message: "No such folder: A",
  });
});

test("a failed program is named", () => {
  expect(failed({ program: "cull.exe", detail: "not found" })).toEqual({
    title: "cull.exe could not be started",
    message: "not found",
  });
  expect(failed({ program: "cull.exe", exit_code: 3 })).toEqual({
    title: "cull.exe failed",
    message: "It started and stopped at once, with exit code 3.",
  });
  expect(failed({ message: "command resolves to empty" })).toEqual({
    title: "The program failed",
    message: "Command resolves to empty",
  });
});
