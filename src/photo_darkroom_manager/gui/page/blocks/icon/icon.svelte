<!-- One of the repeated icons, drawn by IconSprite; size it with a class. -->
<script lang="ts">
  import type { ClassValue } from "svelte/elements";

  import type { IconName } from "./icons";

  let { name, class: look }: { name: IconName; class?: ClassValue } = $props();
</script>

<svg class={["flex-none", look]} aria-hidden="true">
  <use href="#icon-{name}" />
</svg>
