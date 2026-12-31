<!--
  What the page says instead of, or above, its content: reading, nothing to
  show, or what went wrong.
-->
<script lang="ts">
  import type { Snippet } from "svelte";

  let {
    title,
    problem = false,
    children,
  }: { title?: string; problem?: boolean; children?: Snippet } = $props();
</script>

<div
  class={[
    "px-5 py-6",
    problem ? "text-destructive bg-darkroom/10 border-b py-3" : "[&_p]:text-muted-foreground",
  ]}
  role={problem ? "alert" : "status"}
>
  {#if title}
    <h2 class="mb-2 text-lg font-semibold">{title}</h2>
  {/if}
  <div class="flex max-w-prose flex-col items-start gap-2">
    {@render children?.()}
  </div>
</div>
