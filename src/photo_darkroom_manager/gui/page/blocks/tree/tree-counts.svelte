<!--
  A folder's photos, videos and other files, with the sidecars that come with
  the photos and videos in the photos' tooltip; for a batch also a bar with its
  size next to the biggest batch, photos then videos. What is not known is a
  dash; a number that may miss something has a question mark. The tooltip then
  says what could not be read.
-->
<script lang="ts">
  import { Icon } from "$blocks/icon";
  import { NUMBER } from "$blocks/utils";
  import { countWords } from "$tree/folders";
  import type { Counts } from "$server/types";

  let {
    total,
    unread = "",
    biggest,
  }: {
    /** `null`: not known. */
    total: Counts | null;
    /** What could not be read, in words; empty: all is known. */
    unread?: string;
    biggest?: number;
  } = $props();

  const KINDS = [
    { key: "photos", icon: "photo" },
    { key: "videos", icon: "video" },
    { key: "other", icon: "file" },
  ] as const;

  const words = $derived(
    countWords(
      total ?? { photos: 0, videos: 0, sidecars: 0, other: 0, files: 0 },
    ),
  );

  const share = (files: number) => (biggest ? (files / biggest) * 100 : 0);
</script>

{#each KINDS as { key, icon } (key)}
  <span
    class={[
      "flex items-center justify-end gap-1.25",
      total && !total[key] && !unread && "opacity-35",
    ]}
    role="img"
    aria-label={!total
      ? `${words[key]} not known`
      : `${total[key]} ${words[key]}${unread ? ", not all known" : ""}`}
    data-tooltip={unread ? `${words[key]}. ${unread}` : words[key]}
  >
    <Icon name={icon} class="text-muted-foreground size-3.75" />
    {total ? `${NUMBER.format(total[key])}${unread ? "?" : ""}` : "–"}
  </span>
{/each}
{#if biggest !== undefined && total}
  <div
    class="col-span-3 flex h-1 gap-px overflow-hidden rounded-xs"
    data-tooltip="Size next to the biggest batch"
  >
    <i class="bg-muted-foreground block" style:width="{share(total.photos)}%"></i>
    <i class="bg-archive block" style:width="{share(total.videos)}%"></i>
  </div>
{/if}
