<!--
  From where to where a run moves files, with the number that goes, under the
  arrow. In a narrow window the two ends stand above each other.
-->
<script lang="ts">
  import { ArrowDown, ArrowRight } from "@lucide/svelte";

  import type { Ends } from "$actions/changing";

  let { ends, count, counted }: { ends: Ends; count?: string; counted?: string } =
    $props();
</script>

<div
  class="my-4 grid grid-cols-[1fr_auto_1fr] items-center gap-3
    max-mid:grid-cols-1"
>
  {#each [ends.from, ends.to] as end, place (place)}
    <div class={["bg-muted rounded-xl p-4", place === 1 && "order-3"]}>
      <b class="block text-lg wrap-anywhere">{end.title}</b>
      <span class="text-muted-foreground text-[13px] wrap-anywhere">
        {end.detail}
      </span>
    </div>
  {/each}
  <div class="order-2 text-center">
    {#if count}
      <div class="text-2xl font-semibold tabular-nums">{count}</div>
    {/if}
    {#if counted}
      <div class="text-muted-foreground text-[13px]">{counted}</div>
    {/if}
    <ArrowRight class="mx-auto size-7 max-mid:hidden" aria-hidden="true" />
    <ArrowDown class="mx-auto hidden size-7 max-mid:block" aria-hidden="true" />
  </div>
</div>
