// The bar's Settings button, the same on every screen that has one.

import { Settings } from "@lucide/svelte";

import type { BarAction } from "$blocks/app-bar";

export const settingsAction = (onclick: () => void): BarAction => ({
  label: "Settings",
  icon: Settings,
  tooltip: "Folders and programs",
  onclick,
});
