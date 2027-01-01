<!--
  The one tooltip of the whole page; put it on the page once.

  Any element gets it with data-tooltip="...". It shows when the pointer is
  over the element or the keyboard focuses it, and Escape hides it. One
  shared tooltip, because a tooltip component on every button of a big tree
  is slow (dev/design/gui/stack.md). A faded button that must still be focusable
  uses aria-disabled rather than disabled.
-->
<script lang="ts">
  const ID = "shared-tooltip";
  const GAP = 6;

  let anchor = $state<Element | null>(null);
  let text = $state("");
  let box = $state<HTMLDivElement>();
  let left = $state(0);
  let top = $state(0);

  function show(target: EventTarget | null) {
    const found =
      target instanceof Element ? target.closest("[data-tooltip]") : null;
    if (found === anchor) return;
    hide();
    if (!found) return;
    anchor = found;
    text = found.getAttribute("data-tooltip") ?? "";
    found.setAttribute("aria-describedby", ID);
  }

  function hide() {
    anchor?.removeAttribute("aria-describedby");
    anchor = null;
  }

  function showForKeyboard(event: FocusEvent) {
    const target = event.target;
    if (target instanceof Element && target.matches(":focus-visible")) {
      show(target);
    }
  }

  // Below the element, or above it at the bottom edge; inside the window.
  $effect(() => {
    if (!anchor || !box) return;
    const at = anchor.getBoundingClientRect();
    const size = box.getBoundingClientRect();
    const centred = at.left + (at.width - size.width) / 2;
    left = Math.max(GAP, Math.min(centred, innerWidth - size.width - GAP));
    const below = at.bottom + GAP;
    top =
      below + size.height <= innerHeight ? below : at.top - size.height - GAP;
  });
</script>

<svelte:document
  onpointerover={(event) => show(event.target)}
  onpointerleave={hide}
  onfocusin={showForKeyboard}
  onfocusout={hide}
  onkeydown={(event) => event.key === "Escape" && hide()}
  onscrollcapture={hide}
/>

{#if anchor}
  <div
    bind:this={box}
    id={ID}
    role="tooltip"
    class="bg-primary text-primary-foreground pointer-events-none fixed z-50
      w-max max-w-72 rounded-md px-2.5 py-1 text-[13px]"
    style:left="{left}px"
    style:top="{top}px"
  >
    {text}
  </div>
{/if}
