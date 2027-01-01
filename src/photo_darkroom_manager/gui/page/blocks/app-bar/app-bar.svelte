<!--
  The bar at the top: the app's name and what acts on the whole darkroom.
  Its buttons drop their words in a narrow window, never the tooltip.
-->
<script lang="ts" module>
  import type { LucideProps } from "@lucide/svelte";
  import type { Component } from "svelte";

  export interface BarAction {
    label: string;
    icon: Component<LucideProps>;
    tooltip: string;
    onclick?: () => void;
    /** The one that stands out. */
    primary?: boolean;
    /** At work: the icon turns. */
    busy?: boolean;
    /** Faded and doing nothing; the tooltip says why. */
    locked?: boolean;
  }
</script>

<script lang="ts">
  import { Lamp } from "@lucide/svelte";

  let { actions }: { actions: BarAction[] } = $props();
</script>

<header
  class="bg-bar text-bar-foreground flex flex-wrap items-center gap-x-3 gap-y-2
    px-5 py-3 max-mid:gap-x-2 max-mid:px-3"
>
  <h1 class="mr-auto flex items-center gap-2.5 text-xl font-semibold">
    <Lamp class="text-bar-ink size-5.5" aria-hidden="true" />Darkroom
  </h1>
  {#each actions as action (action.label)}
    <button
      type="button"
      class={[
        "inline-flex h-9.5 items-center justify-center gap-1.75 rounded-md border px-3.5",
        "focus-visible:outline-bar-ink whitespace-nowrap outline-none focus-visible:outline-2",
        "focus-visible:outline-offset-2 max-mid:px-2.5",
        action.primary
          ? "bg-bar-foreground text-bar border-transparent font-semibold"
          : "border-bar-border",
        !action.locked && (action.primary ? "hover:opacity-90" : "hover:bg-bar-hover"),
        action.locked && "cursor-default opacity-40",
      ]}
      aria-disabled={action.locked || undefined}
      aria-label={action.label}
      data-tooltip={action.tooltip}
      onclick={() => !action.locked && action.onclick?.()}
    >
      <action.icon
        class={["size-4.5", !!action.busy && "motion-safe:animate-spin"]}
        aria-hidden="true"
      />
      <span class={action.primary ? "" : "max-mid:hidden"}>{action.label}</span>
    </button>
  {/each}
</header>
