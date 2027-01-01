<!--
  The headings of the tree's columns, which stay in view while it scrolls.
  The name heading reverses the order.
-->
<script lang="ts">
  import { ArrowDownAZ, ArrowUpAZ } from "@lucide/svelte";

  import { AREAS, type Area } from "$blocks/area/areas";

  import { AREA_CELL, TREE_GRID } from "./grid";

  let { reversed, onReverse }: { reversed: boolean; onReverse: () => void } =
    $props();

  const ORDER: Area[] = ["darkroom", "showroom", "archive"];
  const Sort = $derived(reversed ? ArrowUpAZ : ArrowDownAZ);
</script>

<div class={[TREE_GRID, "bg-background sticky top-0 z-10 text-[13px] font-semibold"]}>
  <div class="flex items-center py-1.5 max-mid:col-span-3">
    <button
      type="button"
      class="focus-visible:outline-ring flex items-center gap-1.5 rounded-sm
        font-semibold outline-none focus-visible:outline-2"
      data-tooltip="Change the order"
      onclick={onReverse}
    >
      <Sort class="size-4" aria-hidden="true" />
      {reversed ? "Name, Z to A" : "Name, A to Z"}
    </button>
  </div>
  <div class="max-mid:hidden"></div>
  {#each ORDER.map((area) => AREAS[area]) as look (look.title)}
    <div
      class={[
        AREA_CELL,
        look.colour,
        "text-(--area) bg-[color-mix(in_srgb,var(--area)_16%,var(--background))]",
      ]}
    >
      <look.icon class="size-4 flex-none" aria-hidden="true" />{look.title}
    </div>
  {/each}
</div>
