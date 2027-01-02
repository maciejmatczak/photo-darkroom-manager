<!--
  Settings: the three folders, the devices and the two programs, each with its
  reason right under it. It draws what the form holds and knows no rule about settings.
  Leaving with something typed asks first. With no *onBack* it is the first
  screen: there is nowhere to go back to.
-->
<script lang="ts">
  import { untrack } from "svelte";

  import { AREAS } from "$blocks/area/areas";
  import { Button } from "$blocks/button";
  import { Dialog } from "$blocks/dialog";
  import { Input } from "$blocks/input";
  import { NEUTRAL_FOCUS } from "$blocks/input/neutral-focus";
  import { Notice } from "$blocks/notice";
  import { Page } from "$blocks/page";
  import {
    type Field,
    type FolderField,
    type SettingsForm,
  } from "$actions/settings-form.svelte";
  import {
    COMMAND_HINT,
    DEVICES_HINT,
    FOLDER_HINTS,
    heading,
    LABELS,
    PLACEHOLDERS,
  } from "$actions/settings-words";

  let {
    form,
    lock = "",
    canChooseFolder = false,
    onBack,
  }: {
    form: SettingsForm;
    /** Why nothing may be changed now. */
    lock?: string;
    /** There is a window, so the system's folder dialog can be opened. */
    canChooseFolder?: boolean;
    onBack?: () => void;
  } = $props();

  const FOLDERS: FolderField[] = ["darkroom", "showroom", "archive"];
  const COMMANDS = ["cull_command", "edit_command"] as const;

  let element: HTMLFormElement;
  let asking = $state(false);

  const focusField = (field: Field) =>
    element.querySelector<HTMLElement>(`#setting-${field}`)?.focus();

  // The first screen starts where something is to be typed; another on Back.
  function startAtFault(node: HTMLFormElement) {
    element = node;
    untrack(() => {
      if (onBack) return;
      const at = FOLDERS.find((field) => !form.texts[field]) ??
        FOLDERS.find((field) => form.problemOf(field));
      if (at) focusField(at);
    });
  }

  function leave() {
    if (form.saving) return;
    if (form.changed) asking = true;
    else onBack?.();
  }

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (lock) return;
    const at = await form.save();
    if (at) requestAnimationFrame(() => focusField(at));
  }

  // Held down, Enter must not go on to press what comes after.
  function onKeydown(event: KeyboardEvent) {
    if (event.key === "Enter" && event.repeat) event.preventDefault();
  }

  const notes = (field: Field, hint: string) =>
    [
      form.problemOf(field) || form.warningOf(field) ? "note" : "",
      hint,
    ]
      .filter(Boolean)
      .map((part) => (part === "note" ? `setting-${field}-note` : part))
      .join(" ");
</script>

{#snippet note(field: Field)}
  {#if form.problemOf(field)}
    <p
      id="setting-{field}-note"
      class="text-destructive mt-1 text-[13px] wrap-anywhere"
      role="alert"
    >
      {form.problemOf(field)}
    </p>
  {:else if form.warningOf(field)}
    <p
      id="setting-{field}-note"
      class="text-showroom mt-1 text-[13px] font-semibold wrap-anywhere"
      role="status"
    >
      {form.warningOf(field)}
    </p>
  {/if}
{/snippet}

{#snippet textField(field: Field, hint: string, more = "")}
  <div>
    <label for="setting-{field}" class="mb-1 block text-sm font-semibold">
      {LABELS[field]}
    </label>
    <Input
      id="setting-{field}"
      class={NEUTRAL_FOCUS}
      autocomplete="off"
      spellcheck="false"
      readonly={form.saving}
      onkeydown={onKeydown}
      aria-invalid={!!form.problemOf(field) || undefined}
      aria-describedby={notes(
        field,
        `setting-${field}-hint ${more}`.trim(),
      )}
      bind:value={() => form.texts[field],
      (value) => form.type(field, value)}
    />
    {@render note(field)}
    <p
      id="setting-{field}-hint"
      class="text-muted-foreground mt-1 text-[13px]"
    >
      {hint}
    </p>
  </div>
{/snippet}

<Page
  title={heading(!onBack, form.stored)}
  onBack={onBack ? leave : undefined}
>
  {#if form.unreadable}
    <div class="mt-3 rounded-lg border p-3 text-sm" role="alert">
      <p class="text-destructive font-semibold">
        The settings file cannot be read, so the fields are empty.
      </p>
      <p class="wrap-anywhere whitespace-pre-wrap">{form.unreadable}</p>
      <p class="mt-1 wrap-anywhere">
        Saving replaces <code>{form.file}</code>. The old file is kept beside it.
      </p>
    </div>
  {/if}
  <form
    class="mt-4 grid gap-4"
    novalidate
    onsubmit={submit}
    {@attach startAtFault}
  >
    <h3 class="text-lg font-semibold">Folders</h3>
    {#each FOLDERS as field (field)}
      {const look = AREAS[field]}
      <div class={look.colour}>
        <label
          for="setting-{field}"
          class="mb-1 flex items-center gap-2 text-sm font-semibold"
        >
          <look.icon size={16} class="text-(--area)" aria-hidden="true" />
          {LABELS[field]}
        </label>
        <div class="flex gap-2">
          <Input
            id="setting-{field}"
            class={["flex-1", NEUTRAL_FOCUS].join(" ")}
            autocomplete="off"
            spellcheck="false"
            readonly={form.saving}
            onkeydown={onKeydown}
            aria-invalid={!!form.problemOf(field) || undefined}
            aria-describedby={notes(field, `setting-${field}-hint`)}
            bind:value={() => form.texts[field],
            (value) => form.type(field, value)}
          />
          {#if canChooseFolder}
            <Button
              variant="outline"
              aria-label="Choose the {LABELS[field].toLowerCase()} folder"
              disabled={form.choosing || form.saving}
              onclick={() => form.choose(field)}
            >
              Choose…
            </Button>
          {/if}
        </div>
        {@render note(field)}
        <p
          id="setting-{field}-hint"
          class="text-muted-foreground mt-1 text-[13px]"
        >
          {FOLDER_HINTS[field]}
        </p>
      </div>
    {/each}

    <h3 class="text-lg font-semibold">Devices</h3>
    {@render textField("devices", DEVICES_HINT)}

    <h3 class="text-lg font-semibold">Programs</h3>
    <div id="setting-placeholders" class="text-muted-foreground text-[13px]">
      <p>The command that opens a folder. In it you can use:</p>
      <ul>
        {#each PLACEHOLDERS as [placeholder, meaning] (placeholder)}
          <li><code>{placeholder}</code>: {meaning}</li>
        {/each}
      </ul>
    </div>
    {#each COMMANDS as field (field)}
      {@render textField(field, COMMAND_HINT, "setting-placeholders")}
    {/each}

    {#if form.problemOf("transfer")}
      <div class="rounded-lg border p-3" role="alert">
        <p id="setting-transfer-note" class="text-destructive text-sm">
          {form.problemOf("transfer")}
        </p>
        <Button
          id="setting-transfer"
          variant="outline"
          class="mt-2"
          aria-describedby="setting-transfer-note"
          onclick={() => form.useBuiltinTransfer()}
        >
          Use the built-in transfer
        </Button>
      </div>
    {/if}
    {#if form.failure}
      <p class="text-destructive text-sm wrap-anywhere" role="alert">
        {form.failure}
      </p>
    {/if}
    {#if lock}
      <p id="setting-lock" class="text-muted-foreground text-sm" role="status">
        {lock}. Saving waits until it ends.
      </p>
    {/if}
    <div class="flex flex-wrap justify-end gap-2 pb-4">
      {#if onBack}
        <Button variant="outline" disabled={form.saving} onclick={leave}>
          Cancel
        </Button>
      {/if}
      <Button
        type="submit"
        class="aria-disabled:cursor-default aria-disabled:opacity-40"
        aria-disabled={!!lock || form.saving || undefined}
        aria-busy={form.saving || undefined}
        aria-describedby={lock ? "setting-lock" : undefined}
      >
        {form.saving ? "Saving…" : "Save"}
      </Button>
    </div>
  </form>
</Page>

{#if asking}
  <Dialog title="Leave without saving?" onEscape={() => (asking = false)}>
    <p class="text-muted-foreground mb-4">What you typed is lost.</p>
    <div class="flex flex-wrap justify-end gap-2">
      <Button variant="outline" data-focus="" onclick={() => (asking = false)}>
        Keep editing
      </Button>
      <Button onclick={() => onBack?.()}>Discard changes</Button>
    </div>
  </Dialog>
{/if}
