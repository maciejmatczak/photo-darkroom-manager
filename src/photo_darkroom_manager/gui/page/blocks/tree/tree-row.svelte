<!--
  One folder of the tree: arrow, icon by kind, name, counts, and the buttons
  of the three areas. A folder that is not a batch says why instead of counts
  and has only what the server allows on it. A batch's name opens that batch,
  where the screen can show one; so does that of a batch and a device in one.
-->
<script lang="ts">
  import { FolderAction } from "$blocks/action";
  import { AREAS } from "$blocks/area/areas";
  import { Icon, type IconName } from "$blocks/icon";
  import { rowButtons, type Slot } from "$tree/buttons";
  import { looseWords, whyNotRecognised } from "$tree/folders";
  import type { FolderKind } from "$server/types";
  import type { Row } from "$tree/rows";
  import type { Whereabouts } from "$tree/whereabouts";
  import type { Acting } from "$actions/acting";

  import { AREA_CELL, TREE_GRID } from "./grid";
  import TreeCounts from "./tree-counts.svelte";

  let {
    row,
    biggestBatch,
    whereabouts,
    acting,
    lock = "",
    onToggle,
    onOpenBatch,
  }: {
    row: Row;
    biggestBatch: number;
    whereabouts: Whereabouts;
    acting: Acting;
    /** Why nothing that changes files may start now. */
    lock?: string;
    onToggle: (row: Row) => void;
    /** *name* is what was clicked, to come back to. */
    onOpenBatch?: (path: string, name: HTMLElement) => void;
  } = $props();

  const folder = $derived(row.folder);
  const batch = $derived(
    folder.joined?.batch ?? (folder.kind === "batch" ? folder : undefined),
  );
  const buttons = $derived(rowButtons(folder, whereabouts, lock));

  const KIND_ICONS: Record<FolderKind, IconName> = {
    darkroom: "folder",
    device: "device",
    year: "year",
    batch: "batch",
    project: "project",
    publish: "upload",
    bucket: "photo",
    subfolder: "folder",
    unrecognised: "odd",
  };
  const icon = $derived(
    folder.kind === "bucket" && folder.name.toUpperCase() === "VIDEOS"
      ? "video"
      : KIND_ICONS[folder.kind],
  );

  // Higher levels stand out more; what is in a device's folder stands back.
  const LOOKS = {
    darkroom: "",
    year: "bg-accent text-[18px]",
    batch: "bg-muted",
    device: "",
    project: "",
    publish: "text-muted-foreground text-[14px]",
    bucket: "text-muted-foreground text-[14px]",
    subfolder: "text-muted-foreground text-[14px]",
    unrecognised: "text-muted-foreground",
  };
</script>

{#snippet cell(area: keyof typeof AREAS, slots: Slot[])}
  <div
    class={[AREA_CELL, AREAS[area].colour, "bg-(--area)/7 max-mid:min-h-11"]}
  >
    {#each slots as button, place (place)}
      {#if button}
        <FolderAction {button} {acting} />
      {:else}
        <span class="w-8 flex-none"></span>
      {/if}
    {/each}
    {#if area === "darkroom" && looseWords(folder)}
      <span class="text-darkroom text-[13px] leading-tight">
        {looseWords(folder)}
      </span>
    {/if}
    {#if area === "darkroom" && folder.kind === "unrecognised"}
      <span class="text-muted-foreground text-[13px] leading-tight">
        {whyNotRecognised(row.parent)}
      </span>
    {/if}
  </div>
{/snippet}

<!-- Rows out of sight are not laid out: a big tree stays quick. -->
<div
  data-folder={folder.path}
  class={[
    TREE_GRID,
    LOOKS[folder.kind],
    "[content-visibility:auto] [contain-intrinsic-size:auto_45px]",
    "max-mid:[contain-intrinsic-size:auto_89px] hover:shadow-[inset_4px_0_var(--foreground)]",
  ]}
>
  <div
    class="flex min-w-0 items-center gap-2 py-1.5 pr-2.5"
    style:padding-left="{row.depth * 24}px"
  >
    <button
      type="button"
      class={[
        "hover:bg-accent text-foreground flex flex-none rounded-md p-1.25",
        "focus-visible:outline-ring outline-none focus-visible:outline-2",
        !folder.children.length && "invisible",
      ]}
      aria-expanded={row.open}
      aria-label="Folders in {folder.name}"
      onclick={() => onToggle(row)}
    >
      <Icon
        name="open"
        class={["size-3.75 transition-transform", row.open && "rotate-90"]}
      />
    </button>
    <Icon
      name={icon}
      class={[
        folder.kind === "year" ? "size-5.75" : "size-4.5",
        folder.kind === "unrecognised" && "text-darkroom",
      ]}
    />
    {#if batch && onOpenBatch}
      <button
        type="button"
        class="text-foreground focus-visible:outline-ring min-w-0 rounded-sm text-left
          font-semibold wrap-anywhere underline-offset-3 outline-none
          hover:underline focus-visible:outline-2"
        data-tooltip="Open only this batch"
        data-name
        onclick={(event) => onOpenBatch(batch.path, event.currentTarget)}
      >
        {folder.name}
      </button>
    {:else}
      <span class="min-w-0 font-bold wrap-anywhere">{folder.name}</span>
    {/if}
  </div>
  <div
    class="text-foreground grid grid-cols-[1.2fr_1fr_1fr] content-center
      gap-x-1.5 gap-y-0.5 px-2.5 py-1 text-[15px] tabular-nums max-mid:col-span-2"
  >
    {#if folder.total}
      <TreeCounts
        total={folder.total}
        biggest={batch ? biggestBatch : undefined}
      />
    {/if}
  </div>
  {@render cell("darkroom", buttons.darkroom)}
  {@render cell("showroom", buttons.showroom)}
  {@render cell("archive", buttons.archive)}
</div>
