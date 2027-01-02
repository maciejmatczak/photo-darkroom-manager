// When to read the tree the server keeps, on its word that it changed: a
// moment later, unless something else reads the tree meanwhile, as the end of
// a run or of a dialog does.

/** Longer than the server takes from this word to that of the job's end. */
export const NEWS_WAIT_MS = 200;

export function treeNews(read: () => void) {
  let waiting: ReturnType<typeof setTimeout> | undefined;
  const covered = () => clearTimeout(waiting);
  return {
    /** The server says the tree has changed. */
    changed() {
      covered();
      waiting = setTimeout(read, NEWS_WAIT_MS);
    },
    /** The tree is being read anyway. */
    covered,
  };
}
