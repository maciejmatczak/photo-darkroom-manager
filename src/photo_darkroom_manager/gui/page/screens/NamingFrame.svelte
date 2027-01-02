<!--
  What new batch and rename have in common: under the fields given as
  *children*, the paths as they would make them, what must be read first, and
  the two buttons. It shows what will happen, so its button is the
  confirmation. It knows no rule of names.
-->
<script lang="ts" generics="F extends Fields">
  import type { Snippet } from "svelte";

  import { Button } from "$blocks/button";
  import { Dialog } from "$blocks/dialog";
  import type { Fields, NameDialog } from "$actions/name-dialog.svelte";

  import NamingReason from "./NamingReason.svelte";

  let {
    model,
    lock = "",
    title = model.form.title,
    button = model.form.button,
    onClose,
    children,
  }: {
    model: NameDialog<F>;
    /** Why nothing that changes files may start now. */
    lock?: string;
    /** What the dialog and its button say while no answer says otherwise. */
    title?: string;
    button?: string;
    onClose: () => void;
    children: Snippet;
  } = $props();

  let form: HTMLFormElement;

  const answer = $derived(model.answer);
  // While busy the change under way is this dialog's own.
  const locked = $derived(model.busy ? "" : lock);
  const idle = $derived(locked || (answer?.idle ?? ""));

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (locked) return;
    await model.press();
    const at = model.reason?.at;
    if (at && at !== "path" && model.reasonAt(at)) {
      form.querySelector<HTMLElement>(`#name-${at}`)?.focus();
    }
  }

  // Held down, Enter must not go on to press what comes after.
  function onKeydown(event: KeyboardEvent) {
    if (event.key === "Enter" && event.repeat) event.preventDefault();
  }

  const close = () => !model.busy && onClose();
</script>

<Dialog title={answer?.title ?? title} onEscape={close}>
  <!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
  <form
    bind:this={form}
    class="grid gap-3.5"
    novalidate
    onsubmit={submit}
    onkeydown={onKeydown}
  >
    {@render children()}
    <div aria-live="polite" class="text-[13px]">
      {#each answer?.paths ?? [] as { label, path }, number (number)}
        <p class="flex gap-2">
          <span class="text-muted-foreground w-16 flex-none">{label}</span>
          <!-- Every space counts in a folder's name. -->
          <code class="min-w-0 wrap-anywhere whitespace-pre-wrap">{path}</code>
        </p>
      {/each}
      {#if answer?.note}
        <p class="text-darkroom mt-2 text-sm font-semibold">{answer.note}</p>
      {/if}
      <NamingReason {model} at="path" />
    </div>
    {#if model.reasonAt(null) || model.failure}
      <p class="text-destructive text-sm" role="alert">
        {model.failure || model.reasonAt(null)}
      </p>
    {/if}
    {#if idle}
      <p id="name-idle" class="text-muted-foreground text-sm" role="status">
        {idle}
      </p>
    {/if}
    <div class="flex flex-wrap justify-end gap-2">
      <Button variant="outline" disabled={model.busy} onclick={close}>
        Cancel
      </Button>
      <Button
        type="submit"
        class="aria-disabled:cursor-default aria-disabled:opacity-40"
        aria-disabled={!!idle || model.busy || undefined}
        aria-busy={model.busy || undefined}
        aria-describedby={idle ? "name-idle" : undefined}
      >
        {answer?.button ?? button}
      </Button>
    </div>
  </form>
</Dialog>
