<!--
  A filter, with how many it keeps; pressed when on.
-->
<script lang="ts">
  import type { LucideProps } from "@lucide/svelte";
  import type { Component } from "svelte";

  import { NUMBER } from "$blocks/utils";

  let {
    icon: Icon,
    label,
    count,
    pressed,
    tone,
    onclick,
  }: {
    icon: Component<LucideProps>;
    label: string;
    count: number;
    pressed: boolean;
    /** The colour of the icon. */
    tone?: "darkroom" | "showroom";
    onclick?: () => void;
  } = $props();

  const TONES = { darkroom: "text-darkroom", showroom: "text-showroom" };
</script>

<button
  type="button"
  class={[
    "focus-visible:outline-ring inline-flex h-8.5 items-center gap-1.75 rounded-full border",
    "pr-3.25 pl-2.5 whitespace-nowrap outline-none focus-visible:outline-2",
    "focus-visible:outline-offset-2",
    pressed ? "bg-primary text-primary-foreground border-primary" : "hover:bg-accent",
  ]}
  aria-pressed={pressed}
  {onclick}
>
  <Icon
    class={["size-4.5", !pressed && !!tone && TONES[tone]]}
    aria-hidden="true"
  />
  {label} <b class="tabular-nums">{NUMBER.format(count)}</b>
</button>
