// What the page says when an action did not happen: a "no" from the core is
// told apart from a program that failed, which is named.

import { ProgramFailed, Refused } from "$server/api";

export interface Problem {
  title: string;
  message: string;
}

export const sentence = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

export function problemOf(error: unknown): Problem {
  if (error instanceof Refused) {
    return { title: "Nothing was done", message: sentence(error.message) };
  }
  if (error instanceof ProgramFailed) {
    const { message, detail, program, exit_code } = error.reply;
    const all = sentence(detail ? `${message}: ${detail}` : message);
    if (!program) return { title: "The program failed", message: all };
    if (exit_code !== null) {
      return {
        title: `${program} failed`,
        message: `It started and stopped at once, with exit code ${exit_code}.`,
      };
    }
    return { title: `${program} could not be started`, message: detail ?? all };
  }
  return {
    title: "That did not work",
    message: error instanceof Error ? error.message : String(error),
  };
}
