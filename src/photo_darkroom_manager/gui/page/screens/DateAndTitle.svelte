<!-- The date and the title of a batch, each with what is wrong with it. -->
<script lang="ts" generics="F extends Fields">
  import { Input } from "$blocks/input";
  import { NEUTRAL_FOCUS } from "$blocks/input/neutral-focus";
  import type { Fields, NameDialog } from "$actions/name-dialog.svelte";

  import NamingReason from "./NamingReason.svelte";

  let {
    model,
    focus = false,
  }: {
    model: NameDialog<F>;
    /** The dialog starts on the title. */
    focus?: boolean;
  } = $props();
</script>

<div class="grid grid-cols-[9.25rem_minmax(0,1fr)] gap-x-3">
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
      bind:value={() => model.fields.date, (value) => model.type("date", value)}
    />
  </div>
  <div>
    <label for="name-title" class="mb-1 block text-sm font-semibold">
      Title, if you like
    </label>
    <Input
      id="name-title"
      class={NEUTRAL_FOCUS}
      aria-invalid={!!model.reasonAt("title") || undefined}
      aria-describedby={model.reasonAt("title") ? "name-title-reason" : undefined}
      autocomplete="off"
      data-focus={focus ? "" : undefined}
      readonly={model.busy}
      bind:value={() => model.fields.title,
      (value) => model.type("title", value)}
    />
  </div>
  <div class="col-span-2">
    <NamingReason {model} at="date" />
    {#if !model.reasonAt("date")}
      <p id="name-date-hint" class="text-muted-foreground mt-1 text-[13px]">
        YYYY-MM-DD, or YYYY-MM for a month
      </p>
    {/if}
    <NamingReason {model} at="title" />
  </div>
</div>
