<!--
  A question that takes the whole window until answered: the browser's own
  modal dialog, which keeps the focus inside. It starts on the element marked
  ``data-focus`` and goes back to where it was. Escape and the mouse's back
  button call *onEscape*; without it, they do nothing.
-->
<script lang="ts">
  import type { Snippet } from "svelte";

  let {
    title,
    onEscape,
    children,
  }: { title: string; onEscape?: () => void; children: Snippet } = $props();

  function open(node: HTMLDialogElement) {
    const opener = document.activeElement;
    node.showModal();
    node.querySelector<HTMLElement>("[data-focus]")?.focus();
    return () => {
      node.close();
      if (opener instanceof HTMLElement && opener.isConnected) {
        opener.focus({ preventScroll: true });
      }
    };
  }

  const MOUSE_BACK = 3;

  // Never the screen under the dialog: it must not be left.
  function mouseBack(event: MouseEvent) {
    if (event.button !== MOUSE_BACK) return;
    event.preventDefault();
    event.stopPropagation();
    if (event.type === "mouseup") onEscape?.();
  }

  function escape(event: Event) {
    event.preventDefault();
    onEscape?.();
  }

  // The browser closes a dialog on a second Escape whatever is said above.
  function keepOpen(event: KeyboardEvent) {
    if (event.key !== "Escape") return;
    event.preventDefault();
    event.stopPropagation();
    onEscape?.();
  }
</script>

<dialog
  class="bg-popover text-popover-foreground m-auto w-[min(28rem,calc(100vw-2rem))]
    max-h-[calc(100dvh-2rem)] overflow-y-auto rounded-xl border p-5 shadow-2xl
    backdrop:bg-black/50"
  aria-labelledby="dialog-title"
  oncancel={escape}
  onkeydown={keepOpen}
  onmousedown={mouseBack}
  onmouseup={mouseBack}
  {@attach open}
>
  <h2 id="dialog-title" class="mb-4 text-lg font-semibold">{title}</h2>
  {@render children()}
</dialog>
