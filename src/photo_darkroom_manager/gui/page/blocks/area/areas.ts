// The three areas: each one's name, icon and colour, the same everywhere.
// Tailwind finds classes by reading the source, so they are written whole.

import { Archive, BrickWall, Lamp } from "@lucide/svelte";

export type Area = "darkroom" | "showroom" | "archive";

export const AREAS = {
  darkroom: {
    title: "Darkroom",
    icon: Lamp,
    /** Sets --area, which the classes below and in the tree use. */
    colour: "[--area:var(--darkroom)]",
  },
  showroom: {
    title: "Showroom",
    icon: BrickWall,
    colour: "[--area:var(--showroom)]",
  },
  archive: {
    title: "Archive",
    icon: Archive,
    colour: "[--area:var(--archive)]",
  },
} as const;
