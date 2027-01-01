<!--
  The tree: the whole darkroom with its totals, filters and search. It keeps
  what is open, filtered and searched for while the darkroom is read again.
-->
<script lang="ts">
  import {
    BrushCleaning,
    ChevronsDownUp,
    ChevronsUpDown,
    Image,
    Plus,
    Settings,
    TriangleAlert,
    Upload,
    Video,
  } from "@lucide/svelte";
  import { SvelteMap, SvelteSet } from "svelte/reactivity";

  import { AppBar, type BarAction } from "$blocks/app-bar";
  import { Button } from "$blocks/button";
  import { Count } from "$blocks/count";
  import { FilterChip } from "$blocks/filter-chip";
  import { Input } from "$blocks/input";
  import { Notice } from "$blocks/notice";
  import { TreeHeading, TreeRow } from "$blocks/tree";
  import { refreshAction } from "$screens/refresh-action";
  import type { FolderWithActions } from "$server/types";
  import { notBuilt } from "$tree/buttons";
  import { darkroomTotals } from "$tree/folders";
  import { foldersWithContent } from "$tree/open-folders";
  import { isNarrowed, treeRows, type Filter, type Row } from "$tree/rows";
  import type { Whereabouts } from "$tree/whereabouts";
  import type { Acting } from "$actions/acting";

  let {
    darkroom,
    reading,
    problem,
    whereabouts,
    acting,
    lock,
    onRefresh,
    onOpenBatch,
  }: {
    darkroom: FolderWithActions;
    reading: boolean;
    problem: string;
    whereabouts: Whereabouts;
    acting: Acting;
    lock: string;
    onRefresh: () => void;
    onOpenBatch: (path: string, name: HTMLElement) => void;
  } = $props();

  let filter = $state<Filter | null>(null);
  let search = $state("");
  let reversed = $state(false);
  const choices = new SvelteMap<string, boolean>();
  const closedWhileNarrowed = new SvelteSet<string>();

  const criteria = $derived({ filter, search });
  const narrowed = $derived(isNarrowed(criteria));
  const totals = $derived(darkroomTotals(darkroom));
  const rows = $derived(
    treeRows(darkroom, { criteria, reversed, choices, closedWhileNarrowed }),
  );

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
    { label: "Settings", icon: Settings, tooltip: notBuilt("Settings") },
    {
      label: "New batch",
      icon: Plus,
      tooltip: notBuilt("New batch"),
      primary: true,
    },
  ]);

  const FILTERS = [
    { key: "untidy", label: "Untidy", icon: BrushCleaning, tone: "darkroom" },
    { key: "publish", label: "To publish", icon: Upload, tone: "showroom" },
    { key: "odd", label: "Not a batch", icon: TriangleAlert, tone: undefined },
  ] as const;
</script>

<AppBar {actions} />
<section
  class="flex flex-wrap items-center gap-x-8.5 gap-y-3.5 border-b px-5 py-4
    max-mid:gap-x-5 max-mid:px-3"
>
  <Count icon={Image} value={totals.photos} label="photos" />
  <Count icon={Video} value={totals.videos} label="videos" />
  <Count icon={BrushCleaning} value={totals.untidy} label="untidy photos and videos" />
  <Count icon={Upload} value={totals.toPublish} label="files to publish" />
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
      placeholder="Find a batch"
      aria-label="Find a batch"
      bind:value={() => search, (value) => {
        closedWhileNarrowed.clear();
        search = value;
      }}
    />
  </div>
</section>
{#if problem}
  <Notice title="Reading failed" problem>
    <p>{problem}</p>
    <p>What you see is what was read before.</p>
  </Notice>
{/if}
<main>
  {#if !darkroom.children.length}
    <Notice title="The darkroom is empty">
      <p>
        Begin with a batch: run
        <code>darkroom new-batch Camera --date 2026-12</code> in a terminal, copy
        your photos into it, then press Refresh.
      </p>
    </Notice>
  {:else}
    <TreeHeading {reversed} onReverse={() => (reversed = !reversed)} />
    {#each rows as row (row.folder.path)}
      <TreeRow
        {row}
        biggestBatch={totals.biggestBatch}
        {whereabouts}
        {acting}
        {lock}
        onToggle={toggle}
        {onOpenBatch}
      />
    {:else}
      <Notice title="No batch matches">
        <Button variant="outline" onclick={clearNarrowing}>
          Show everything
        </Button>
      </Notice>
    {/each}
  {/if}
</main>
