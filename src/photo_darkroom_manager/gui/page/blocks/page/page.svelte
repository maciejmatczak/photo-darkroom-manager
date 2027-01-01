<!--
  A screen that fills the window: a way back, its heading, and its content.
  Back, Escape and the mouse's back button leave it. The focus starts on Back,
  so that Enter never starts a run by accident. A screen with nowhere to go
  back to has no *onBack*.
-->
<script lang="ts">
  import { ArrowLeft } from "@lucide/svelte";
  import type { Snippet } from "svelte";

  import { Button } from "$blocks/button";

  let {
    title,
    onBack,
    children,
  }: { title: string; onBack?: () => void; children: Snippet } = $props();

  const MOUSE_BACK = 3;

  function leaveOnEscape(event: KeyboardEvent) {
    // A note that Escape dismissed has said so.
    if (event.key !== "Escape" || event.defaultPrevented || !onBack) return;
    // Else this same key press closes a dialog that leaving opens to ask.
    event.preventDefault();
    onBack();
  }

  function leaveOnMouseBack(event: MouseEvent) {
    if (event.button !== MOUSE_BACK) return;
    event.preventDefault();
    if (event.type === "mouseup") onBack?.();
  }

  const focus = (node: HTMLElement) => node.focus({ preventScroll: true });
</script>

<svelte:window
  onkeydown={leaveOnEscape}
  onmousedown={leaveOnMouseBack}
  onmouseup={leaveOnMouseBack}
/>

<main class="mx-auto max-w-3xl px-6 py-5 max-mid:px-3">
  {#if onBack}
    <Button variant="ghost" class="-ml-2.5" onclick={onBack} {@attach focus}>
      <ArrowLeft aria-hidden="true" />Back
    </Button>
  {/if}
  <h2 class="mt-2 text-3xl leading-tight font-semibold wrap-anywhere">
    {title}
  </h2>
  {@render children()}
</main>
