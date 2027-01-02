<!--
  A number from the disk with what it counts: icon, number, word. Not known, it
  is a dash; when it may miss something, it has a question mark; either way the
  tooltip says what could not be read.
-->
<script lang="ts">
  import type { Component } from "svelte";

  import { NUMBER } from "$blocks/utils";

  let {
    icon: Icon,
    value,
    label,
    tooltip,
    unread = "",
  }: {
    icon: Component;
    /** `null`: not known. */
    value: number | null;
    label: string;
    /** More about the number, if there is more. */
    tooltip?: string;
    /** What could not be read, in words; empty: all is known. */
    unread?: string;
  } = $props();

  const note = $derived(
    [tooltip, unread].filter(Boolean).join(". ") || undefined,
  );
</script>

<div class="flex items-center gap-2.5" data-tooltip={note}>
  <Icon class="text-muted-foreground size-6.5" aria-hidden="true" />
  <div>
    <b class="block text-[22px] leading-tight font-semibold tabular-nums">
      {value === null ? "–" : `${NUMBER.format(value)}${unread ? "?" : ""}`}
    </b>
    <span class="text-muted-foreground text-[13px]">{label}</span>
  </div>
</div>
