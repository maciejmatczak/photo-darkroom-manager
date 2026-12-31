<!--
  Every building block on one page, so a difference is easy to see. Reached by
  address (#blocks) only.
-->
<script lang="ts">
  import { BrushCleaning, FolderOpen, Image } from "@lucide/svelte";

  import { Button } from "$blocks/button";
  import { Count } from "$blocks/count";
  import { Input } from "$blocks/input";
  import { Section } from "$blocks/section";

  const AREAS = ["darkroom", "showroom", "archive"] as const;
  const VARIANTS = ["default", "outline", "secondary", "ghost"] as const;
</script>

<main class="mx-auto grid max-w-3xl gap-6 p-6">
  <h1 class="text-2xl font-semibold">Building blocks</h1>

  <div class="grid gap-2">
    <h2 class="font-semibold">Button</h2>
    <div class="flex flex-wrap items-center gap-2">
      {#each VARIANTS as variant (variant)}
        <Button {variant}><FolderOpen />{variant}</Button>
      {/each}
      <Button variant="outline" disabled data-tooltip="Nothing to tidy">
        <BrushCleaning />faded
      </Button>
      <Button
        variant="ghost"
        size="icon"
        aria-label="Open folder"
        data-tooltip="Open folder"
      >
        <FolderOpen />
      </Button>
    </div>
  </div>

  <div class="grid gap-2">
    <h2 class="font-semibold">Count</h2>
    <Count icon={Image} value={12345} label="photos" />
  </div>

  <div class="grid gap-2">
    <h2 class="font-semibold">Section</h2>
    {#each AREAS as area (area)}
      <Section {area}>What the {area} holds.</Section>
    {/each}
  </div>

  <div class="grid gap-2">
    <h2 class="font-semibold">Tooltip</h2>
    <p>
      <button
        type="button"
        class="underline decoration-dotted"
        data-tooltip="One tooltip, shared by every element that asks"
      >
        Point at me, or reach me with Tab
      </button>
    </p>
  </div>

  <div class="grid gap-2">
    <h2 class="font-semibold">Input</h2>
    <Input type="search" placeholder="Find a batch" aria-label="Find a batch" />
  </div>
</main>
