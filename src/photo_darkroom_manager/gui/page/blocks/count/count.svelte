<!--
  A number from the disk with what it counts: icon, number, word.
-->
<script lang="ts">
  import type { Component } from "svelte";

  import { NUMBER } from "$blocks/utils";

  let {
    icon: Icon,
    value,
    label,
    tooltip,
  }: {
    icon: Component;
    value: number;
    label: string;
    /** More about the number, if there is more. */
    tooltip?: string;
  } = $props();
</script>

<div class="flex items-center gap-2.5" data-tooltip={tooltip}>
  <Icon class="text-muted-foreground size-6.5" aria-hidden="true" />
  <div>
    <b class="block text-[22px] leading-tight font-semibold tabular-nums">
      {NUMBER.format(value)}
    </b>
    <span class="text-muted-foreground text-[13px]">{label}</span>
  </div>
</div>
