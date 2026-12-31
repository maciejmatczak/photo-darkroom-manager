<!--
  One of the three areas, in its colour and with its icon, on every screen.
-->
<script lang="ts">
  import type { Snippet } from "svelte";

  import { AREAS, type Area } from "$blocks/area/areas";

  let { area, children }: { area: Area; children: Snippet } = $props();

  const look = $derived(AREAS[area]);
</script>

<section class={["rounded-xl bg-(--area)/10 p-4", look.colour]}>
  <h2 class="mb-3 flex items-center gap-2 text-lg font-semibold text-(--area)">
    <look.icon size={18} aria-hidden="true" />{look.title}
  </h2>
  {@render children()}
</section>
