<!--
  The bar at the bottom of every screen but the run's own: how far the run is,
  or how it ended. It stays at the window's edge; the space it covers is kept
  free below the content.
-->
<script lang="ts">
  import {
    CircleCheck,
    CircleStop,
    LoaderCircle,
    TriangleAlert,
  } from "@lucide/svelte";
  import type { Snippet } from "svelte";

  let {
    kind,
    title,
    detail,
    children,
    buttons,
  }: {
    kind: "running" | "done" | "stopped" | "trouble";
    title: string;
    detail?: string;
    /** The progress, while running. */
    children?: Snippet;
    buttons: Snippet;
  } = $props();

  let height = $state(0);
</script>

<div style:height="{height}px"></div>
<section
  bind:offsetHeight={height}
  aria-label="Run"
  class="bg-background fixed inset-x-0 bottom-0 z-40 flex flex-wrap
    items-center gap-x-4 gap-y-2 border-t-2 px-5 py-3 shadow-lg
    max-mid:px-3"
>
  {#if kind === "running"}
    <LoaderCircle
      class="text-darkroom size-5 flex-none motion-safe:animate-spin"
      aria-hidden="true"
    />
  {:else if kind === "done"}
    <CircleCheck class="text-archive size-5 flex-none" aria-hidden="true" />
  {:else if kind === "stopped"}
    <CircleStop
      class="text-muted-foreground size-5 flex-none"
      aria-hidden="true"
    />
  {:else}
    <TriangleAlert class="text-darkroom size-5 flex-none" aria-hidden="true" />
  {/if}
  <div class="min-w-0">
    <strong class="block wrap-anywhere">{title}</strong>
    {#if detail}
      <span class="text-muted-foreground tabular-nums">{detail}</span>
    {/if}
  </div>
  <div class="min-w-32 flex-1">{@render children?.()}</div>
  <div class="flex flex-wrap gap-2">{@render buttons()}</div>
</section>
