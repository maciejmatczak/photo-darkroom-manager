<!--
  A folder's photos, videos and other files; for a batch also a bar with its
  size next to the biggest batch, photos then videos.
-->
<script lang="ts">
  import { Icon } from "$blocks/icon";
  import { NUMBER } from "$blocks/utils";
  import type { Counts } from "$server/types";

  let { total, biggest }: { total: Counts; biggest?: number } = $props();

  const KINDS = [
    { key: "photos", icon: "photo", word: "photos" },
    { key: "videos", icon: "video", word: "videos" },
    { key: "other", icon: "file", word: "other files" },
  ] as const;

  const share = (files: number) => (biggest ? (files / biggest) * 100 : 0);
</script>

{#each KINDS as { key, icon, word } (key)}
  <span
    class={["flex items-center justify-end gap-1.25", !total[key] && "opacity-35"]}
    role="img"
    aria-label="{total[key]} {word}"
    data-tooltip={word}
  >
    <Icon name={icon} class="text-muted-foreground size-3.75" />
    {NUMBER.format(total[key])}
  </span>
{/each}
{#if biggest !== undefined}
  <div
    class="col-span-3 flex h-1 gap-px overflow-hidden rounded-xs"
    data-tooltip="Size next to the biggest batch"
  >
    <i class="bg-muted-foreground block" style:width="{share(total.photos)}%"></i>
    <i class="bg-archive block" style:width="{share(total.videos)}%"></i>
  </div>
{/if}
