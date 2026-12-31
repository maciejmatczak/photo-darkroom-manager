<!--
  One of the three areas, in its colour and with its icon, on every screen.
-->
<script lang="ts">
  import { Archive, BrickWall, Lamp } from "@lucide/svelte";
  import type { Snippet } from "svelte";

  let {
    area,
    children,
  }: { area: "darkroom" | "showroom" | "archive"; children: Snippet } =
    $props();

  // Tailwind finds classes by reading the source, so they are written whole.
  const AREAS = {
    darkroom: {
      title: "Darkroom",
      icon: Lamp,
      tint: "bg-darkroom/10",
      ink: "text-darkroom",
    },
    showroom: {
      title: "Showroom",
      icon: BrickWall,
      tint: "bg-showroom/10",
      ink: "text-showroom",
    },
    archive: {
      title: "Archive",
      icon: Archive,
      tint: "bg-archive/10",
      ink: "text-archive",
    },
  };

  const look = $derived(AREAS[area]);
</script>

<section class={["rounded-xl p-4", look.tint]}>
  <h2 class={["mb-3 flex items-center gap-2 text-lg font-semibold", look.ink]}>
    <look.icon size={18} aria-hidden="true" />{look.title}
  </h2>
  {@render children()}
</section>
