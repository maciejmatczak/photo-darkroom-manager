<!--
  A folder's photos, videos and other files, with the sidecars that come with
  the photos and videos in the photos' tooltip; for a batch also a bar with its
  size next to the biggest batch, photos then videos.
-->
<script lang="ts">
  import { Icon } from "$blocks/icon";
  import { NUMBER } from "$blocks/utils";
  import { countWords } from "$tree/folders";
  import type { Counts } from "$server/types";

  let { total, biggest }: { total: Counts; biggest?: number } = $props();

  const KINDS = [
    { key: "photos", icon: "photo" },
    { key: "videos", icon: "video" },
    { key: "other", icon: "file" },
  ] as const;

  const words = $derived(countWords(total));

  const share = (files: number) => (biggest ? (files / biggest) * 100 : 0);
</script>

{#each KINDS as { key, icon } (key)}
  <span
    class={["flex items-center justify-end gap-1.25", !total[key] && "opacity-35"]}
    role="img"
    aria-label="{total[key]} {words[key]}"
    data-tooltip={words[key]}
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
