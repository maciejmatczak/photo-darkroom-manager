import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { NEWS_WAIT_MS, treeNews } from "./tree-news";

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

test("a changed tree is read once, a moment later", () => {
  const read = vi.fn();
  const news = treeNews(read);

  news.changed();
  news.changed();
  expect(read).not.toHaveBeenCalled();
  vi.advanceTimersByTime(NEWS_WAIT_MS);

  expect(read).toHaveBeenCalledTimes(1);
});

test("a reading for another reason is enough", () => {
  const read = vi.fn();
  const news = treeNews(read);

  news.changed();
  news.covered();
  vi.advanceTimersByTime(NEWS_WAIT_MS);

  expect(read).not.toHaveBeenCalled();
});
