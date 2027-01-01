import { expect, test } from "vitest";

import { compared, fileFacts, sizeWords } from "./file-words";

const names = { mine: "Yours", other: "the album's" };
const file = (size: number, modified = "2026-10-18T19:14:00Z") => ({
  size,
  modified,
});

test("a size reads in the steps the file manager uses", () => {
  expect(sizeWords(1)).toBe("1 byte");
  expect(sizeWords(900)).toBe("900 bytes");
  expect(sizeWords(2048)).toBe("2.0 KB");
  expect(sizeWords(7_130_317)).toBe("6.8 MB");
});

test("sizes that differ and read alike are given in bytes too", () => {
  const [mine, other] = fileFacts(file(7_130_317), file(7_130_318));

  expect(mine[1]).toBe("6.8 MB (7,130,317 bytes)");
  expect(other[1]).toBe("6.8 MB (7,130,318 bytes)");
  expect(fileFacts(file(5), file(5))[0][1]).toBe("5 bytes");
});

test("two files are told apart by age and size, never by which is better", () => {
  const old = file(10, "2026-10-13T07:02:00Z");

  expect(compared(file(20), old, names)).toBe("Yours is newer, Yours is bigger");
  expect(compared(old, file(20), names)).toBe(
    "The album's is newer, the album's is bigger",
  );
  expect(compared(file(10), file(10), names)).toBe(
    "Both were saved at the same time, both are the same size",
  );
});
