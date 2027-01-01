<!--
  A question that takes the whole window until answered: the browser's own
  modal dialog, which keeps the focus inside and gives it back. Escape calls
  *onEscape*; without it, Escape does nothing.
-->
<script lang="ts">
  import type { Snippet } from "svelte";

  let {
    title,
    onEscape,
    children,
  }: { title: string; onEscape?: () => void; children: Snippet } = $props();

  function open(node: HTMLDialogElement) {
    node.showModal();
    return () => node.close();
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
    rounded-xl border p-5 shadow-2xl backdrop:bg-black/50"
  aria-labelledby="dialog-title"
  oncancel={escape}
  onkeydown={keepOpen}
  {@attach open}
>
  <h2 id="dialog-title" class="mb-4 text-lg font-semibold">{title}</h2>
  {@render children()}
</dialog>
