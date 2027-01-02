<!--
  The tree: the darkroom, or what one device sees of it, as the server gave
  it, with its totals, filters and search. It keeps what is open, filtered
  and searched for while the darkroom is read again or another device's tree
  is taken.
-->
<script lang="ts">
  import {
    BrushCleaning,
    ChevronsDownUp,
    ChevronsUpDown,
    Image,
    Plus,
    TriangleAlert,
    Upload,
    Video,
  } from "@lucide/svelte";
  import { tick, untrack } from "svelte";
  import { SvelteMap, SvelteSet } from "svelte/reactivity";

  import { AppBar, type BarAction } from "$blocks/app-bar";
  import { Button } from "$blocks/button";
  import { Count } from "$blocks/count";
  import { FilterChip } from "$blocks/filter-chip";
  import { Input } from "$blocks/input";
  import { Notice } from "$blocks/notice";
  import { TreeHeading, TreeRow } from "$blocks/tree";
  import DeviceSwitch from "$screens/DeviceSwitch.svelte";
  import { refreshAction } from "$screens/refresh-action";
  import { settingsAction } from "$screens/settings-action";
  import type { FolderWithActions } from "$server/types";
  import { darkroomTotals, unreadWords } from "$tree/folders";
  import { foldersWithContent } from "$tree/open-folders";
  import { isNarrowed, treeRows, type Filter, type Row } from "$tree/rows";
  import type { Acting } from "$actions/acting";
  import { movedChoices } from "$tree/open-folders";

  let {
    darkroom,
    devices,
    device,
    switchingTo,
    found,
    hidden,
    onDevice,
    reading,
    problem,
    acting,
    lock,
    onRefresh,
    onOpenBatch,
    onNewBatch,
    onSettings,
  }: {
    darkroom: FolderWithActions;
    /** The devices to choose from. */
    devices: string[];
    /** The one whose view `darkroom` is; `null`: all. */
    device: string | null;
    /** The one chosen whose view is on its way; `undefined`: none is. */
    switchingTo: string | null | undefined;
    /** With a device: how many batches have it, and how many are hidden. */
    found: number;
    hidden: number;
    /** Done once that device's view is `darkroom`. */
    onDevice: (device: string | null) => Promise<void>;
    reading: boolean;
    problem: string;
    acting: Acting;
    lock: string;
    onRefresh: () => void;
    onOpenBatch: (path: string, name: HTMLElement) => void;
    onNewBatch: () => void;
    onSettings: () => void;
  } = $props();

  let main: HTMLElement;

  /** A folder was renamed: it stays as open or closed as it was. */
  export function moved(from: string, to: string) {
    movedChoices(choices, from, to);
  }

  /**
   * Show the row of the batch at *path*: open its year, and clear the filters
   * and the search if they hide it. Returns whether they were cleared. The
   * rest stays as it was.
   */
  export async function reveal(path: string): Promise<boolean> {
    const year = path.slice(0, path.lastIndexOf("/"));
    choices.set(year, true);
    closedWhileNarrowed.delete(year);
    await tick();
    const rowOfBatch = () =>
      rows.find(({ folder }) => (folder.batch ?? folder).path === path);
    let cleared = false;
    for (const clear of [clearNarrowing, () => onDevice(null)]) {
      if (rowOfBatch()) break;
      await clear();
      cleared = true;
      await tick();
    }
    const row = rowOfBatch();
    if (row) showRow(row.folder.path);
    return cleared;
  }

  function showRow(path: string) {
    const row = main.querySelector(`[data-folder="${CSS.escape(path)}"]`);
    const name = row?.querySelector<HTMLElement>("[data-name]");
    if (!row || !name) return;
    name.focus({ preventScroll: true });
    // Rows that were not laid out may have had their height guessed.
    const inView = () => {
      const { top, bottom } = row.getBoundingClientRect();
      if (top < 60 || bottom > innerHeight - 90) {
        row.scrollIntoView({ block: "center" });
      }
    };
    inView();
    requestAnimationFrame(inView);
  }

  let filter = $state<Filter | null>(null);
  let search = $state("");
  let reversed = $state(false);
  const choices = new SvelteMap<string, boolean>();
  const closedWhileNarrowed = new SvelteSet<string>();

  const criteria = $derived({ filter, search });
  const narrowed = $derived(isNarrowed(criteria));
  const totals = $derived(darkroomTotals(darkroom));
  const unread = $derived(unreadWords(darkroom));
  const rows = $derived(
    treeRows(darkroom, { criteria, reversed, choices, closedWhileNarrowed }),
  );

  // Another device's tree: what was closed over matches says nothing of it.
  $effect.pre(() => {
    device;
    untrack(() => closedWhileNarrowed.clear());
  });

  function toggle({ folder, open, aboveMatch }: Row) {
    if (!aboveMatch) choices.set(folder.path, !open);
    else if (open) closedWhileNarrowed.add(folder.path);
    else closedWhileNarrowed.delete(folder.path);
  }

  function setAll(open: boolean) {
    closedWhileNarrowed.clear();
    for (const folder of foldersWithContent(darkroom)) {
      choices.set(folder.path, open);
      if (!open && narrowed) closedWhileNarrowed.add(folder.path);
    }
  }

  function filterBy(next: Filter | null) {
    closedWhileNarrowed.clear();
    filter = next;
  }

  function clearNarrowing() {
    filterBy(null);
    search = "";
  }

  const actions = $derived<BarAction[]>([
    {
      label: "Open all",
      icon: ChevronsUpDown,
      tooltip: "Open every folder",
      onclick: () => setAll(true),
    },
    {
      label: "Close all",
      icon: ChevronsDownUp,
      tooltip: "Close every folder",
      onclick: () => setAll(false),
    },
    refreshAction(reading, onRefresh),
    settingsAction(onSettings),
    {
      label: "New batch",
      icon: Plus,
      tooltip: lock || "Create a batch",
      locked: !!lock,
      onclick: onNewBatch,
      primary: true,
    },
  ]);

  const FILTERS = [
    { key: "untidy", label: "Untidy", icon: BrushCleaning, tone: "darkroom" },
    { key: "publish", label: "To publish", icon: Upload, tone: "showroom" },
    { key: "odd", label: "Not recognised", icon: TriangleAlert, tone: undefined },
  ] as const;
</script>

<AppBar {actions} />
<section
  class="flex flex-wrap items-center gap-x-8.5 gap-y-3.5 border-b px-5 py-4
    max-mid:gap-x-5 max-mid:px-3"
>
  <Count icon={Image} value={totals.photos} label="photos" {unread} />
  <Count icon={Video} value={totals.videos} label="videos" {unread} />
  <Count
    icon={BrushCleaning}
    value={totals.untidy}
    label="untidy photos and videos"
    {unread}
  />
  <Count icon={Upload} value={totals.toPublish} label="files to publish" {unread} />
  <div class="flex w-full flex-wrap items-center justify-between gap-x-5 gap-y-3">
    {#if devices.length}
      <DeviceSwitch
        {devices}
        device={switchingTo === undefined ? device : switchingTo}
        busy={switchingTo !== undefined}
        {onDevice}
      />
    {/if}
    <div class="ml-auto flex flex-wrap items-center gap-2 max-mid:ml-0">
      {#each FILTERS as { key, label, icon, tone } (key)}
        <FilterChip
          {icon}
          {label}
          {tone}
          count={totals.matching[key]}
          pressed={filter === key}
          onclick={() => filterBy(filter === key ? null : key)}
        />
      {/each}
      <Input
        type="search"
        class="w-42"
        placeholder={device === null ? "Batch or device" : "Batch"}
        aria-label={device === null ? "Find a batch or device" : "Find a batch"}
        bind:value={() => search, (value) => {
          closedWhileNarrowed.clear();
          search = value;
        }}
      />
    </div>
  </div>
</section>
{#if problem}
  <Notice title="Reading failed" problem>
    <p>{problem}</p>
    <p>What you see is what was read before.</p>
  </Notice>
{/if}
<main bind:this={main}>
  {#if !darkroom.children.length && !hidden}
    <Notice title="The darkroom is empty">
      <p>
        Begin with a batch: press New batch, copy your photos into its device's
        folder, then press Refresh.
      </p>
    </Notice>
  {:else}
    <TreeHeading {reversed} onReverse={() => (reversed = !reversed)} />
    {#each rows as row (row.folder.path)}
      <TreeRow
        {row}
        biggestBatch={totals.biggestBatch}
        {acting}
        {lock}
        onToggle={toggle}
        {onOpenBatch}
      />
    {:else}
      {#if narrowed}
        <Notice title="Nothing matches">
          <Button variant="outline" onclick={clearNarrowing}>
            Show everything
          </Button>
        </Notice>
      {/if}
    {/each}
    {#if device !== null && !found && !unread && !narrowed}
      <Notice title="No batch has {device} yet">
        <Button variant="outline" onclick={() => onDevice(null)}>
          Show all devices
        </Button>
      </Notice>
    {/if}
    {#if device !== null && hidden}
      <p class="text-muted-foreground px-5 py-3.5 text-sm max-mid:px-3">
        {hidden === 1
          ? `1 batch without ${device} is hidden.`
          : `${hidden} batches without ${device} are hidden.`}
      </p>
    {/if}
  {/if}
</main>
