<!--
  A heading and what is listed under it, each with why: clashes, failed files,
  files left alone. Items out of sight are not laid out, so thousands stay
  usable.
-->
<script lang="ts">
  import { TriangleAlert } from "@lucide/svelte";

  import type { Listed } from "$actions/changing";

  let {
    title,
    items,
    warning = false,
  }: { title: string; items: Listed[]; warning?: boolean } = $props();
</script>

<section class="my-4">
  <h3 class={["mb-2 flex items-center gap-2 font-semibold", warning && "text-darkroom"]}>
    {#if warning}<TriangleAlert class="size-4.5" aria-hidden="true" />{/if}
    {title}
  </h3>
  <ul class="border-t">
    {#each items as { names, why }, place (place)}
      <li
        class="grid grid-cols-2 gap-x-4 border-b py-1.5 text-[14px]
          [content-visibility:auto] [contain-intrinsic-size:auto_34px]
          max-mid:grid-cols-1"
      >
        <span class="wrap-anywhere">{names.join(", ")}</span>
        <span class="text-muted-foreground wrap-anywhere">{why.join("; ")}</span>
      </li>
    {/each}
  </ul>
</section>
