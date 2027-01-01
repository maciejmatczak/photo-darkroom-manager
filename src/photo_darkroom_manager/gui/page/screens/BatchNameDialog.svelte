<!--
  The dialog of new batch and rename: the device, the date and the title, the
  path as they would make it, and a reason next to what is wrong. It shows what
  will happen, so its button is the confirmation. It knows no rule of names.
-->
<script lang="ts">
  import { untrack } from "svelte";

  import { Button } from "$blocks/button";
  import { Dialog } from "$blocks/dialog";
  import { Input } from "$blocks/input";
  import type { Field, NameDialog } from "$actions/name-dialog.svelte";

  let {
    model,
    devices,
    lock = "",
    onClose,
  }: {
    model: NameDialog;
    /** The known devices, to choose one; not given: the device is fixed. */
    devices?: string[];
    /** Why nothing that changes files may start now. */
    lock?: string;
    onClose: () => void;
  } = $props();

  // What the dialog starts with; what changes later is the user's doing.
  const start = untrack(() => {
    const { device } = model.fields;
    // A device that was asked for is chosen; with none known, one is typed.
    const typed =
      !!devices &&
      (devices.length === 0 || (!!device && !devices.includes(device)));
    return {
      typed,
      focus: !devices || device ? "title" : typed ? "device" : "choice",
    };
  });
  let another = $state(start.typed);
  const first = start.focus;

  // The app's focus colour is the one of errors; a field in order must not
  // look like a wrong one.
  const NEUTRAL_FOCUS =
    "focus-visible:not-aria-invalid:border-foreground " +
    "focus-visible:not-aria-invalid:ring-foreground/25";

  let form: HTMLFormElement;

  const answer = $derived(model.answer);
  const idle = $derived(lock || (answer?.idle ?? ""));

  function choose(device: string) {
    another = false;
    model.type("device", device);
  }

  function chooseAnother() {
    if (another) return;
    another = true;
    model.clear("device");
    requestAnimationFrame(() => focusField("device"));
  }

  const focusField = (field: Field) =>
    form.querySelector<HTMLElement>(`#name-${field}`)?.focus();

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (lock) return;
    await model.press();
    const at = model.reason?.at;
    if (at && at !== "path" && model.reasonAt(at)) focusField(at);
  }

  // Held down, Enter must not go on to press what comes after.
  function onKeydown(event: KeyboardEvent) {
    if (event.key === "Enter" && event.repeat) event.preventDefault();
  }

  const close = () => !model.busy && onClose();
</script>

{#snippet reason(at: Field | "path")}
  {#if model.reasonAt(at)}
    <p id="name-{at}-reason" class="text-destructive mt-1 text-[13px]" role="alert">
      {model.reasonAt(at)}
    </p>
  {/if}
{/snippet}

<Dialog title={model.form.title} onEscape={close}>
  <form bind:this={form} class="grid gap-3.5" novalidate onsubmit={submit}>
    <!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
    <div role="group" aria-labelledby="name-device-label" onkeydown={onKeydown}>
      <span id="name-device-label" class="mb-1 block text-sm font-semibold">
        Device
      </span>
      {#if devices}
        {#if devices.length}
          <div
            class="flex max-h-36 flex-wrap gap-1.5 overflow-y-auto p-0.5"
            aria-describedby={model.reasonAt("device")
              ? "name-device-reason"
              : undefined}
          >
            {#each devices as device, number (device)}
              <Button
                variant={!another && model.fields.device === device
                  ? "default"
                  : "outline"}
                class="h-auto min-h-9 max-w-full wrap-anywhere whitespace-normal"
                aria-pressed={!another && model.fields.device === device}
                data-focus={first === "choice" && number === 0 ? "" : undefined}
                disabled={model.busy}
                onclick={() => choose(device)}
              >
                {device}
              </Button>
            {/each}
            <Button
              variant={another ? "default" : "outline"}
              class="min-h-9"
              aria-pressed={another}
              disabled={model.busy}
              onclick={chooseAnother}
            >
              Another
            </Button>
          </div>
        {/if}
        {#if another}
          <Input
            id="name-device"
            class="mt-1.5 {NEUTRAL_FOCUS}"
            aria-label="New device's name"
            aria-invalid={!!model.reasonAt("device") || undefined}
            aria-describedby={model.reasonAt("device")
              ? "name-device-reason"
              : undefined}
            autocomplete="off"
            data-focus={first === "device" ? "" : undefined}
            readonly={model.busy}
            bind:value={() => model.fields.device,
            (value) => model.type("device", value)}
          />
        {/if}
        {@render reason("device")}
      {:else}
        <p class="wrap-anywhere">{model.fields.device}</p>
      {/if}
    </div>
    <div>
      <label for="name-date" class="mb-1 block text-sm font-semibold">Date</label>
      <Input
        id="name-date"
        class={NEUTRAL_FOCUS}
        aria-invalid={!!model.reasonAt("date") || undefined}
        aria-describedby={model.reasonAt("date")
          ? "name-date-reason"
          : "name-date-hint"}
        autocomplete="off"
        readonly={model.busy}
        onkeydown={onKeydown}
        bind:value={() => model.fields.date,
        (value) => model.type("date", value)}
      />
      {@render reason("date")}
      {#if !model.reasonAt("date")}
        <p id="name-date-hint" class="text-muted-foreground mt-1 text-[13px]">
          YYYY-MM-DD, or YYYY-MM for a month
        </p>
      {/if}
    </div>
    <div>
      <label for="name-title" class="mb-1 block text-sm font-semibold">
        Title, if you like
      </label>
      <Input
        id="name-title"
        class={NEUTRAL_FOCUS}
        aria-invalid={!!model.reasonAt("title") || undefined}
        aria-describedby={model.reasonAt("title")
          ? "name-title-reason"
          : undefined}
        autocomplete="off"
        data-focus={first === "title" ? "" : undefined}
        readonly={model.busy}
        onkeydown={onKeydown}
        bind:value={() => model.fields.title,
        (value) => model.type("title", value)}
      />
      {@render reason("title")}
    </div>
    <div aria-live="polite" class="text-[13px]">
      {#each answer?.paths ?? [] as { label, path } (label)}
        <p class="flex gap-2">
          <span class="text-muted-foreground w-16 flex-none">{label}</span>
          <!-- Every space counts in a folder's name. -->
          <code class="min-w-0 wrap-anywhere whitespace-pre-wrap">{path}</code>
        </p>
      {/each}
      {#if answer?.note}
        <p class="text-darkroom mt-2 text-sm font-semibold">{answer.note}</p>
      {/if}
      {@render reason("path")}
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
        {model.form.button}
      </Button>
    </div>
  </form>
</Dialog>
