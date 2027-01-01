// The app's focus colour is the one of errors; a field in order must not look
// like a wrong one. To be added to an Input of a form. dev/todo.md holds the
// question of the whole page's focus colour.

export const NEUTRAL_FOCUS =
  "focus-visible:not-aria-invalid:border-foreground " +
  "focus-visible:not-aria-invalid:ring-foreground/25";
