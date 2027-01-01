<!--
  The dialog of new batch and of adding devices: a new batch by its date and
  title, or one that is there, from a list; then a box for each device. The
  devices that the batch has are ticked and stay so.
-->
<script lang="ts">
  import { tick, untrack } from "svelte";

  import { Button } from "$blocks/button";
  import { Input } from "$blocks/input";
  import { NEUTRAL_FOCUS } from "$blocks/input/neutral-focus";
  import type { NameDialog } from "$actions/name-dialog.svelte";
  import type { NewBatchFields } from "$actions/new-batch";
  import type { BatchToChoose } from "$tree/folders";

  import DateAndTitle from "./DateAndTitle.svelte";
  import NamingFrame from "./NamingFrame.svelte";
  import NamingReason from "./NamingReason.svelte";

  let {
    model,
    devices,
    batches,
    lock,
    onClose,
  }: {
    model: NameDialog<NewBatchFields>;
    /** The known devices, in order. */
    devices: string[];
    /** The batches that are there, newest first. */
    batches: BatchToChoose[];
    lock: string;
    onClose: () => void;
  } = $props();

  const fields = $derived(model.fields);
  const isIn = (names: string[], name: string) =>
    names.some((other) => other.toLowerCase() === name.toLowerCase());

  /** The batch that would get devices: chosen, or found by its name. */
  const target = $derived(
    fields.existing ? fields.batch : (model.answer?.addsTo ?? null),
  );
  const chosen = $derived(batches.find(({ path }) => path === target));
  const there = $derived(chosen?.devices ?? []);
  const offered = $derived([
    ...devices,
    ...there.filter((name) => !isIn(devices, name)),
  ]);
  const boxes = $derived(
    offered.map((device) => {
      const fixed = isIn(there, device);
      return { device, fixed, on: fixed || fields[list].includes(device) };
    }),
  );
  const list = $derived(fields.existing ? "add" : "make");
  const asksDevices = $derived(!fields.existing || fields.batch !== null);

  // What the dialog starts with; what changes later is the user's doing.
  let another = $state(untrack(() => !offered.length));
  const first = untrack(() =>
    another ? "another" : !fields.existing && fields.make.length ? "title" : "box",
  );

  /** The first box that can be ticked; -1: none. */
  const firstOpen = untrack(() =>
    offered.findIndex((device) => !isIn(there, device)),
  );

  let search = $state("");
  const found = $derived(
    batches.filter(({ name }) =>
      name.toLowerCase().includes(search.trim().toLowerCase()),
    ),
  );

  let group = $state<HTMLElement>();

  /** Put the focus on the first of *selectors* there is, once it is drawn. */
  async function focusOn(...selectors: string[]) {
    await tick();
    const form = group?.closest("form");
    for (const selector of selectors) {
      const node = form?.querySelector<HTMLElement>(selector);
      if (node) return node.focus();
    }
  }

  function choose(batch: string | null) {
    model.change({ batch, add: [] });
    if (batch === null) focusOn("#name-search");
    else focusOn("[data-device]:not(:disabled)", "#name-device", "[data-another]");
  }

  function flip(device: string) {
    const ticked = fields[list];
    model.chooseDevices({
      [list]: ticked.includes(device)
        ? ticked.filter((name) => name !== device)
        : devices.filter((name) => name === device || ticked.includes(name)),
    });
  }

  function typeAnother() {
    another = true;
    focusOn("#name-device");
  }
</script>

<NamingFrame
  {model}
  {lock}
  {onClose}
  title={fields.existing ? "Add devices" : undefined}
  button={fields.existing ? "Add device" : undefined}
>
  <div bind:this={group} role="group" aria-labelledby="name-batch-label">
    <span id="name-batch-label" class="mb-1 block text-sm font-semibold">
      Batch
    </span>
    <div class="bg-muted grid grid-cols-2 gap-1 rounded-lg p-1">
      {#each [{ label: "New", existing: false }, { label: "Existing", existing: true }] as { label, existing } (label)}
        <Button
          variant={fields.existing === existing ? "default" : "ghost"}
          size="sm"
          aria-pressed={fields.existing === existing}
          disabled={model.busy}
          onclick={() => model.change({ existing })}
        >
          {label}
        </Button>
      {/each}
    </div>
  </div>
  {#if !fields.existing}
    <DateAndTitle {model} focus={first === "title"} />
  {:else if fields.batch === null}
    <div class="grid gap-1.5">
      <Input
        id="name-search"
        type="search"
        class={NEUTRAL_FOCUS}
        aria-label="Find a batch"
        placeholder="Find a batch"
        autocomplete="off"
        bind:value={search}
        onkeydown={(event) => event.key === "Enter" && event.preventDefault()}
      />
      <ul class="max-h-52 overflow-y-auto rounded-md border" aria-label="Batches">
        {#each found as { path, name, devices: has } (path)}
          <li class="border-b last:border-b-0">
            <button
              type="button"
              class="hover:bg-muted focus-visible:outline-ring flex min-h-10 w-full
                items-baseline justify-between gap-3 px-2.5 py-1.5 text-left text-sm
                outline-none focus-visible:outline-2 focus-visible:-outline-offset-2"
              onclick={() => choose(path)}
            >
              <span class="font-semibold wrap-anywhere">{name}</span>
              <span class="text-muted-foreground text-right text-[13px]">
                {has.join(", ")}
              </span>
            </button>
          </li>
        {:else}
          <li class="text-muted-foreground p-2.5 text-sm">
            {batches.length
              ? "No batch has this in its name."
              : "There is no batch yet."}
          </li>
        {/each}
      </ul>
    </div>
  {:else}
    <div
      class="border-foreground flex items-center justify-between gap-3 rounded-md
        border py-1.5 pr-1.5 pl-3"
    >
      <span class="font-semibold wrap-anywhere">
        {chosen?.name ?? fields.batch}
      </span>
      <Button
        variant="outline"
        size="sm"
        disabled={model.busy}
        onclick={() => choose(null)}
      >
        Change
      </Button>
    </div>
  {/if}
  {#if asksDevices}
    <div
      role="group"
      aria-labelledby="name-device-label"
      aria-describedby={model.reasonAt("device") ? "name-device-reason" : undefined}
    >
      <span id="name-device-label" class="mb-1 block text-sm font-semibold">
        Devices
      </span>
      <div class="flex max-h-36 flex-wrap gap-1.5 overflow-y-auto p-0.5">
        {#each boxes as { device, fixed, on }, number (device)}
          <label
            class={[
              "flex min-h-9 items-center gap-2 rounded-md border px-2.5 text-sm font-medium",
              "has-focus-visible:outline-foreground has-focus-visible:outline-2",
              fixed ? "bg-muted" : "cursor-pointer",
              on && !fixed && "border-foreground",
            ]}
          >
            <input
              type="checkbox"
              class="accent-foreground size-4 flex-none outline-none"
              data-device
              data-focus={first === "box" && number === firstOpen ? "" : undefined}
              checked={on}
              disabled={fixed || model.busy}
              onchange={() => flip(device)}
            />
            <span class="wrap-anywhere">{device}</span>
            {#if fixed}
              <span class="text-muted-foreground text-[13px] font-normal">
                there already
              </span>
            {/if}
          </label>
        {/each}
        {#if !another}
          <Button
            variant="outline"
            class="border-dashed"
            data-another
            data-focus={first === "box" && firstOpen < 0 ? "" : undefined}
            disabled={model.busy}
            onclick={typeAnother}
          >
            Another…
          </Button>
        {/if}
      </div>
      {#if another}
        <Input
          id="name-device"
          class="mt-1.5 {NEUTRAL_FOCUS}"
          aria-label="New device's name"
          placeholder="The device's name"
          aria-invalid={!!model.reasonAt("device") || undefined}
          aria-describedby={model.reasonAt("device")
            ? "name-device-reason"
            : undefined}
          autocomplete="off"
          data-focus={first === "another" ? "" : undefined}
          readonly={model.busy}
          bind:value={() => fields.other,
          (other) => model.chooseDevices({ other })}
        />
      {/if}
      <NamingReason {model} at="device" />
    </div>
  {/if}
</NamingFrame>
