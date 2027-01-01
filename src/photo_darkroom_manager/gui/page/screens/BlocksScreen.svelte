<!--
  Every building block on one page, so a difference is easy to see. Reached by
  address (#blocks) only.
-->
<script lang="ts">
  import { BrushCleaning, FolderOpen, Image, RotateCw } from "@lucide/svelte";

  import { createActing } from "$actions/acting";
  import { ActionButton } from "$blocks/action";
  import { AppBar } from "$blocks/app-bar";
  import { Button } from "$blocks/button";
  import { Count } from "$blocks/count";
  import { FilterChip } from "$blocks/filter-chip";
  import { Input } from "$blocks/input";
  import { Notice } from "$blocks/notice";
  import { Section } from "$blocks/section";
  import { TreeHeading, TreeRow } from "$blocks/tree";
  import { darkroomTotals } from "$tree/folders";
  import { foldersWithContent } from "$tree/open-folders";
  import { treeRows } from "$tree/rows";
  import { sampleDarkroom } from "$tree/sample-darkroom";
  import type { RowButton } from "$tree/buttons";
  import { knownWhereabouts } from "$tree/whereabouts";

  const AREAS = ["darkroom", "showroom", "archive"] as const;
  const VARIANTS = ["default", "outline", "secondary", "ghost"] as const;

  // Every kind of row: all folders of a made-up darkroom, open.
  const rows = treeRows(sampleDarkroom, {
    criteria: { filter: null, search: "" },
    reversed: false,
    choices: new Map(
      foldersWithContent(sampleDarkroom).map((f) => [f.path, true]),
    ),
    closedWhileNarrowed: new Set(),
  });
  const { biggestBatch } = darkroomTotals(sampleDarkroom);

  // One batch has an album, the showroom of the other is away.
  const whereabouts = knownWhereabouts([
    {
      path: "Camera/2026/2026-10-12 Walk",
      album: { there: true, problem: null },
      archive_folder: { there: false, problem: null },
      album_shared_with: ["Phone"],
    },
    {
      path: "Phone/2026/2026-08 Lake",
      album: { there: null, problem: "the showroom is not reachable" },
      archive_folder: { there: true, problem: null },
      album_shared_with: [],
    },
  ]);

  // Every click fails, to show the note.
  const fail = async () => {
    throw new Error("This page only shows how it looks.");
  };
  const acting = createActing({
    open: fail,
    cull: fail,
    edit: fail,
    open_album: fail,
    open_archive: fail,
  });

  const sample: RowButton = {
    action: "cull",
    label: "Cull",
    state: "outline",
    works: true,
    count: 0,
    iconOnly: false,
    tooltip: "Cull",
    name: "Cull",
  };
  let noted = $state(true);
</script>

<main class="mx-auto grid max-w-3xl gap-6 p-6">
  <h1 class="text-2xl font-semibold">Building blocks</h1>

  <div class="grid gap-2">
    <h2 class="font-semibold">App bar</h2>
    <AppBar
      actions={[
        { label: "Refresh", icon: RotateCw, tooltip: "Read everything again" },
        { label: "Reading…", icon: RotateCw, tooltip: "At work", busy: true },
        { label: "Primary", icon: FolderOpen, tooltip: "Primary", primary: true },
      ]}
    />
  </div>

  <div class="grid gap-2">
    <h2 class="font-semibold">Filter</h2>
    <div class="flex flex-wrap gap-2">
      <FilterChip icon={BrushCleaning} label="Off" count={2} pressed={false} tone="darkroom" />
      <FilterChip icon={BrushCleaning} label="On" count={2} pressed tone="darkroom" />
    </div>
  </div>

  <div class="grid gap-2">
    <h2 class="font-semibold">Notice</h2>
    <Notice title="Nothing matches">
      <Button variant="outline">Show everything</Button>
    </Notice>
    <Notice title="Reading failed" problem><p>Why it failed.</p></Notice>
  </div>

  <div class="grid gap-2">
    <h2 class="font-semibold">Button</h2>
    <div class="flex flex-wrap items-center gap-2">
      {#each VARIANTS as variant (variant)}
        <Button {variant}><FolderOpen />{variant}</Button>
      {/each}
      <Button variant="outline" disabled data-tooltip="Nothing to tidy">
        <BrushCleaning />faded
      </Button>
      <Button
        variant="ghost"
        size="icon"
        aria-label="Open folder"
        data-tooltip="Open folder"
      >
        <FolderOpen />
      </Button>
    </div>
  </div>

  <div class="grid gap-2 [--area:var(--darkroom)]">
    <h2 class="font-semibold">Action button</h2>
    <div class="flex flex-wrap items-center gap-2">
      <ActionButton button={sample} />
      <ActionButton button={sample} busy />
      <ActionButton button={{ ...sample, state: "looking" }} />
      <ActionButton button={{ ...sample, state: "faded" }} />
      <ActionButton button={{ ...sample, state: "due", count: 12 }} />
      <ActionButton button={sample} size="large" />
    </div>
  </div>

  <div class="grid gap-2 pb-24 [--area:var(--darkroom)]">
    <h2 class="font-semibold">Problem note, at its button</h2>
    <div>
      <ActionButton
        button={sample}
        problem={noted
          ? {
              title: "cull.exe could not be started",
              message: "The system cannot find the file specified.",
            }
          : undefined}
        onRun={() => (noted = true)}
        onDismiss={() => (noted = false)}
      />
    </div>
  </div>

  <div class="grid gap-2">
    <h2 class="font-semibold">Count</h2>
    <Count icon={Image} value={12345} label="photos" />
  </div>

  <div class="grid gap-2">
    <h2 class="font-semibold">Section</h2>
    {#each AREAS as area (area)}
      <Section {area}>What the {area} holds.</Section>
    {/each}
  </div>

  <div class="grid gap-2">
    <h2 class="font-semibold">Tooltip</h2>
    <p>
      <button
        type="button"
        class="underline decoration-dotted"
        data-tooltip="One tooltip, shared by every element that asks"
      >
        Point at me, or reach me with Tab
      </button>
    </p>
  </div>

  <div class="grid gap-2">
    <h2 class="font-semibold">Input</h2>
    <Input type="search" placeholder="Find a batch" aria-label="Find a batch" />
  </div>
</main>

<!-- The tree takes the whole width, as on its screen. -->
<h2 class="px-6 pb-2 font-semibold">Tree</h2>
<TreeHeading reversed={false} onReverse={() => {}} />
{#each rows as row (row.folder.path)}
  <TreeRow {row} {biggestBatch} {whereabouts} {acting} onToggle={() => {}} />
{/each}
