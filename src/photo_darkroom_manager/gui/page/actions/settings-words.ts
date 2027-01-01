// The words of the settings screen.

import { plural } from "./run-words";
import type { Field, FolderField } from "./settings-form.svelte";

export const LABELS: Record<Field, string> = {
  darkroom: "Darkroom",
  showroom: "Showroom",
  archive: "Archive",
  devices: "Your devices",
  cull_command: "Cull with",
  edit_command: "Edit with",
  transfer: "Moving files",
};

export const FOLDER_HINTS: Record<FolderField, string> = {
  darkroom: "Where your shoots are worked on. It must be there now.",
  showroom: "Where published photos go.",
  archive: "Where batches are kept for good.",
};

export const DEVICES_HINT =
  "Names with commas between them, like Camera, Phone. The first is your " +
  "main device. Any other folder in a batch is kept and archived, never tidied.";

export const COMMAND_HINT = "Leave it empty to hide the button.";

/** The placeholders of a command, explained once, for both commands. */
export const PLACEHOLDERS: [string, string][] = [
  ["{folder}", "the folder you open"],
  ["{first_image_in_folder}", "the first photo directly in it, by name"],
];

export function heading(forced: boolean, stored: boolean): string {
  if (!forced) return "Settings";
  return stored ? "The settings need fixing" : "Set up Darkroom";
}

/** The line at the bottom after a save: the warnings that remain follow. */
export function savedLine(
  warnings: Record<string, string>,
  keptCopy: string | null,
): string {
  const parts = ["Settings saved"];
  const remaining = Object.entries(warnings);
  if (keptCopy) parts.push(`The old file is kept as ${keptCopy}`);
  if (remaining.length) {
    parts.push(
      `${plural(remaining.length, "warning")}: ` +
        remaining
          .map(([field, why]) => `${LABELS[field as Field] ?? field}: ${why}`)
          .join(" "),
    );
  }
  return parts.join(". ");
}
