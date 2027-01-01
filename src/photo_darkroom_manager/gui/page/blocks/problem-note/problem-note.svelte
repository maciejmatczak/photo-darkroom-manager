<!--
  The message where the user clicked, when something did not happen. It floats
  below *anchor*, above everything, so it never moves the rows; it is read out
  as it appears, and stays until dismissed with its button or Escape. Put it
  right after its anchor, so Tab goes from one to the other.
-->
<script lang="ts">
  import { TriangleAlert, X } from "@lucide/svelte";

  let {
    anchor,
    title,
    message,
    onDismiss,
  }: {
    anchor: HTMLElement;
    title: string;
    message: string;
    onDismiss: () => void;
  } = $props();

  const GAP = 6;
  const EDGE = 8;

  function dismiss() {
    anchor.focus({ preventScroll: true });
    onDismiss();
  }

  // Follows the anchor, through scrolling, resizing and rows that move.
  function below(node: HTMLElement) {
    node.showPopover();
    let frame = 0;
    const follow = () => {
      const at = anchor.getBoundingClientRect();
      const size = node.getBoundingClientRect();
      // Without the scrollbar, which would cover the note's edge.
      const width = document.documentElement.clientWidth;
      const left = Math.min(at.left, width - size.width - EDGE);
      const under = at.bottom + GAP;
      const over = at.top - size.height - GAP;
      const fits = under + size.height <= innerHeight || over < 0;
      node.style.left = `${Math.max(EDGE, left)}px`;
      node.style.top = `${fits ? under : over}px`;
      frame = requestAnimationFrame(follow);
    };
    follow();
    return () => cancelAnimationFrame(frame);
  }

  // Before a screen's own use of Escape, and only while the note can be seen.
  function dismissOnEscape(event: KeyboardEvent) {
    if (event.key !== "Escape" || !anchor.checkVisibility()) return;
    event.preventDefault();
    dismiss();
  }
</script>

<svelte:window onkeydowncapture={dismissOnEscape} />

<div
  popover="manual"
  class="bg-popover text-popover-foreground border-darkroom fixed inset-auto m-0
    w-max max-w-[min(360px,calc(100vw-16px))] rounded-lg border-2 p-3 text-left
    text-[14px] font-normal whitespace-normal shadow-lg"
  {@attach below}
>
  <div class="flex items-start gap-2.5">
    <TriangleAlert class="text-darkroom mt-0.5 size-4.5 flex-none" aria-hidden="true" />
    <div role="alert" class="min-w-0">
      <strong class="block font-semibold">{title}</strong>
      <span class="wrap-anywhere">{message}</span>
    </div>
    <button
      type="button"
      class="hover:bg-accent focus-visible:outline-ring flex-none rounded-md p-1
        outline-none focus-visible:outline-2"
      aria-label="Dismiss"
      data-tooltip="Dismiss (Esc)"
      onclick={dismiss}
    >
      <X class="size-4" aria-hidden="true" />
    </button>
  </div>
</div>
