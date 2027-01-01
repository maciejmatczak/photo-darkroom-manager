<!--
  How far a run is: one tile per file, or one bar when there are too many to
  tell apart or when *bar* asks for it. Tiles before *done* are filled, the one
  being worked on is ringed. A screen reader gets the numbers, not the tiles.
-->
<script lang="ts">
  import { progressWords } from "$actions/run-words";

  let {
    done,
    total,
    label,
    running = true,
    bar = false,
  }: {
    done: number;
    total: number;
    label: string;
    running?: boolean;
    bar?: boolean;
  } = $props();

  const MOST_TILES = 240;

  const asBar = $derived(bar || total > MOST_TILES || !total);
  const percent = $derived(total ? (done * 100) / total : 0);
</script>

<div
  role="progressbar"
  aria-label={label}
  aria-valuemin={0}
  aria-valuemax={total || undefined}
  aria-valuenow={total ? done : undefined}
  aria-valuetext={progressWords(done, total)}
>
  {#if asBar}
    <div class="bg-muted h-3 overflow-hidden rounded-full">
      <div class="bg-darkroom h-full" style:width="{percent}%"></div>
    </div>
  {:else}
    <div class="flex flex-wrap gap-1.25">
      {#each { length: total } as _, index (index)}
        <i
          class={[
            "h-4.75 w-6.5 rounded-xs",
            index < done ? "bg-darkroom" : "bg-muted",
            running &&
              index === done &&
              "outline-foreground outline-2 outline-offset-1",
          ]}
        ></i>
      {/each}
    </div>
  {/if}
</div>
