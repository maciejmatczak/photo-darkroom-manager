// The columns shared by the tree's heading and rows: name, counts and the
// three areas. Below "mid" the areas take a second line.

export const TREE_GRID =
  "grid items-stretch border-b pl-5 " +
  "grid-cols-[minmax(230px,1fr)_206px_336px_176px_150px] " +
  "max-wide:grid-cols-[minmax(190px,1fr)_180px_240px_112px_86px] " +
  "max-mid:grid-cols-[minmax(0,1fr)_120px_100px] max-mid:pl-2.5";

/** An area's cell in a row. */
export const AREA_CELL =
  "flex items-center gap-1.5 border-l-3 border-background px-2.5 py-1.5 " +
  "max-wide:gap-1 max-wide:px-1.5";
