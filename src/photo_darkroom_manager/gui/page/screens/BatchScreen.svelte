<!--
  One batch: the same counts and buttons as its row, larger, each area with a
  line of text, and its folders as tree rows, the devices' and any other, with
  what is done to each. While the tree shows one device, so does this page: only
  that device's folder, and what is hidden is named and can be shown. Which
  folders are open is kept here, apart from the tree's. Back, Escape and the mouse's back button leave it.
-->
<script lang="ts">
  import { ArrowLeft, Camera, File, Image, Video } from "@lucide/svelte";
  import { SvelteMap } from "svelte/reactivity";

  import { FolderAction } from "$blocks/action";
  import { AppBar } from "$blocks/app-bar";
  import { Button } from "$blocks/button";
  import { Count } from "$blocks/count";
  import { Notice } from "$blocks/notice";
  import { Section } from "$blocks/section";
  import { TreeRow } from "$blocks/tree";
  import { refreshAction } from "$screens/refresh-action";
  import { settingsAction } from "$screens/settings-action";
  import type { FolderWithActions } from "$server/types";
  import {
    archiveLine,
    darkroomLine,
    hiddenOf,
    showroomLine,
  } from "$tree/batch-page";
  import { rowButtons, type RowButton } from "$tree/buttons";
  import {
    countWords,
    listed,
    looseWords,
    shownName,
    unreadWords,
  } from "$tree/folders";
  import { treeRows, type Row } from "$tree/rows";
  import type { Acting } from "$actions/acting";

  let {
    entry,
    all,
    path,
    device,
    whole = $bindable(),
    reading,
    problem,
    acting,
    lock,
    active,
    onRefresh,
    onBack,
    onSettings,
  }: {
    /** The batch as the tree has it; `undefined`: the tree has it not. */
    entry: FolderWithActions | undefined;
    /**
     * With a device: the batch of all devices, once asked for and there;
     * `null`: it is gone.
     */
    all: FolderWithActions | null | undefined;
    path: string;
    /** The one that the tree shows; `null`: all. */
    device: string | null;
    /** Show all devices here, whatever the tree shows. */
    whole: boolean;
    reading: boolean;
    problem: string;
    acting: Acting;
    lock: string;
    /** False while another screen shows over this one. */
    active: boolean;
    onRefresh: () => void;
    onBack: () => void;
    onSettings: () => void;
  } = $props();

  /** Whether all devices are on show here. */
  const everything = $derived(device === null || (whole && !!all));
  const batch = $derived(
    device !== null && everything ? (all ?? undefined) : entry,
  );
  const only = $derived(everything ? null : device);
  const hidden = $derived(batch ? hiddenOf(batch) : []);
  const hidesSome = $derived(
    !!hidden.length || (!!entry?.batch && !!looseWords(entry.batch)),
  );
  const above = $derived(
    path.slice(0, path.lastIndexOf("/")).replaceAll("/", " / "),
  );
  const unread = $derived(batch ? unreadWords(batch) : "");
  const buttons = $derived(batch && rowButtons(batch, lock));

  const choices = new SvelteMap<string, boolean>();
  const rows = $derived(
    batch
      ? treeRows(batch, {
          criteria: { filter: null, search: "" },
          reversed: false,
          choices,
          closedWhileNarrowed: new Set(),
        })
      : [],
  );
  const toggle = ({ folder, open }: Row) => choices.set(folder.path, !open);

  const words = $derived(batch?.total && countWords(batch.total));

  const inColumn = (slots: (RowButton | null)[] = []) =>
    slots.filter((button) => button !== null);
  const darkroomButtons = $derived(
    inColumn(buttons?.darkroom).filter(
      ({ action }) => action !== "rename" && action !== "add_device",
    ),
  );
  const rename = $derived(
    inColumn(buttons?.darkroom).find((b) => b.action === "rename"),
  );
  const addDevice = $derived(
    inColumn(buttons?.darkroom).find((b) => b.action === "add_device"),
  );

  function leaveOnEscape(event: KeyboardEvent) {
    // A note that Escape dismissed has said so.
    if (active && event.key === "Escape" && !event.defaultPrevented) onBack();
  }

  const MOUSE_BACK = 3;

  function leaveOnMouseBack(event: MouseEvent) {
    if (!active || event.button !== MOUSE_BACK) return;
    event.preventDefault();
    if (event.type === "mouseup") onBack();
  }

  const focus = (node: HTMLElement) => node.focus({ preventScroll: true });
</script>

<svelte:window
  onkeydown={leaveOnEscape}
  onmousedown={leaveOnMouseBack}
  onmouseup={leaveOnMouseBack}
/>

<AppBar
  actions={[
    refreshAction(reading, onRefresh, "Read this batch again"),
    settingsAction(onSettings),
  ]}
/>
{#if problem}
  <Notice title="Reading failed" problem>
    <p>{problem}</p>
    <p>What you see is what was read before.</p>
  </Notice>
{/if}
<main class="mx-auto grid max-w-[1180px] gap-5 px-6 py-5 max-mid:px-3">
  <div>
    <Button
      variant="ghost"
      class="-ml-2.5"
      data-tooltip="Back to the darkroom (Esc)"
      onclick={onBack}
      {@attach focus}
    >
      <ArrowLeft aria-hidden="true" />Darkroom
    </Button>
  </div>
  {#if !batch && device !== null && !whole && all}
    <Notice title="{all.name} has no folder of {device}">
      <Button variant="outline" onclick={() => (whole = true)}>
        Show all devices
      </Button>
    </Notice>
  {:else if !batch && (device === null || all === null)}
    <Notice title="This batch is no longer there">
      <p>
        <code class="wrap-anywhere">{path}</code> was renamed, moved or removed.
      </p>
      <Button variant="outline" onclick={onBack}>Back to the darkroom</Button>
    </Notice>
  {:else if batch}
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div class="min-w-0">
        <h2 class="text-3xl leading-tight font-semibold wrap-anywhere">
          {shownName(batch)}
        </h2>
        <p class="text-muted-foreground">{above}</p>
        {#if device !== null}
          <p class="mt-1.5 flex min-h-8 flex-wrap items-center gap-x-2.5 gap-y-1">
            {#if only !== null}
              <span class="flex items-center gap-1.5 font-semibold">
                <Camera class="size-4.5" aria-hidden="true" />{only} only
              </span>
            {/if}
            {#if only !== null && hidden.length}
              <span class="text-muted-foreground">
                {listed(hidden)}
                {hidden.length > 1 ? "are" : "is"} hidden
              </span>
            {/if}
            {#if only === null || hidesSome}
              <Button variant="outline" size="sm" onclick={() => (whole = !whole)}>
                {only === null ? `Show ${device} only` : "Show all devices"}
              </Button>
            {/if}
          </p>
        {/if}
      </div>
      {#if rename}
        <div class="[--area:var(--darkroom)]">
          <FolderAction button={rename} {acting} size="large" />
        </div>
      {/if}
    </div>
    {#if batch.total || batch.problem}
      <div class="flex flex-wrap gap-x-8.5 gap-y-3.5">
        <Count
          icon={Image}
          value={batch.total?.photos ?? null}
          label="photos"
          tooltip={words?.photos}
          {unread}
        />
        <Count
          icon={Video}
          value={batch.total?.videos ?? null}
          label="videos"
          {unread}
        />
        <Count
          icon={File}
          value={batch.total?.other ?? null}
          label="other files"
          {unread}
        />
      </div>
    {/if}
    <div class="grid grid-cols-[2fr_1fr_1fr] gap-3 max-mid:grid-cols-1">
      {#each [{ area: "darkroom", line: darkroomLine(batch), slots: darkroomButtons }, { area: "showroom", line: showroomLine(batch), slots: inColumn(buttons?.showroom) }, { area: "archive", line: archiveLine(batch), slots: inColumn(buttons?.archive) }] as const as { area, line, slots } (area)}
        <Section {area}>
          <p class="mb-3 text-[13px] wrap-anywhere">{line}</p>
          <div class="flex flex-wrap gap-2">
            {#each slots as button (button.action)}
              <FolderAction {button} {acting} size="large" />
            {/each}
          </div>
        </Section>
      {/each}
    </div>
    <div>
      <div class="mb-2 flex items-center justify-between gap-3">
        <h3 class="text-lg font-semibold">Folders</h3>
        {#if addDevice}
          <div class="[--area:var(--darkroom)]">
            <FolderAction button={addDevice} {acting} size="large" />
          </div>
        {/if}
      </div>
      {#each rows as row (row.folder.path)}
        <TreeRow
          {row}
          biggestBatch={0}
          {acting}
          {lock}
          onToggle={toggle}
        />
      {:else}
        <p class="text-muted-foreground">
          {batch.problem ? `Not known: ${unread}` : "There is no folder here."}
        </p>
      {/each}
    </div>
  {/if}
</main>
