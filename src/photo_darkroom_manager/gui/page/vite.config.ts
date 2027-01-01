import { fileURLToPath, URL } from "node:url";

import { svelte } from "@sveltejs/vite-plugin-svelte";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vite";

const folder = (name: string) =>
  fileURLToPath(new URL(`./${name}`, import.meta.url));

export default defineConfig({
  plugins: [tailwindcss(), svelte()],
  // The same names as "paths" in tsconfig.json.
  resolve: {
    alias: {
      $actions: folder("actions"),
      $design: folder("design"),
      $blocks: folder("blocks"),
      $screens: folder("screens"),
      $server: folder("server"),
      $tree: folder("tree"),
    },
  },
  build: {
    // The server serves this folder, and the wheel holds it.
    outDir: "../built",
    emptyOutDir: true,
  },
});
