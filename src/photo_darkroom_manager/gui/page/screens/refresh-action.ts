// The bar's refresh button, the same on every screen that has one.

import { RotateCw } from "@lucide/svelte";

import type { BarAction } from "$blocks/app-bar";

export const refreshAction = (
  reading: boolean,
  onclick: () => void,
  tooltip = "Read everything again",
): BarAction => ({
  label: reading ? "Reading…" : "Refresh",
  icon: RotateCw,
  tooltip,
  busy: reading,
  onclick,
});
