<!--
  After a run that did not do everything: what happened in words, every file
  that failed with why, and a way to the folders. It is given words.
-->
<script lang="ts">
  import { Button } from "$blocks/button";
  import { ListedItems } from "$blocks/listed";
  import { Page } from "$blocks/page";
  import type { ResultWords } from "$actions/changing";
  import type { Snippet } from "svelte";

  let {
    words,
    onBack,
    backLabel,
    children,
  }: {
    words: ResultWords;
    onBack: () => void;
    backLabel: string;
    /** More buttons, like opening the folder. */
    children?: Snippet;
  } = $props();
</script>

<Page title={words.title} {onBack}>
  <div class="my-4 grid gap-1" role="status">
    {#each words.lines as line (line)}
      <p class="wrap-anywhere">{line}</p>
    {/each}
  </div>
  {#if words.failed.length}
    <ListedItems title="Could not be moved" items={words.failed} warning />
  {/if}
  {#each words.more ?? [] as { title, items } (title)}
    <ListedItems {title} {items} warning />
  {/each}
  {#if words.leftAlone.length}
    <ListedItems title="Left alone" items={words.leftAlone} warning />
  {/if}
  {#if words.log}
    <p class="text-muted-foreground my-3 text-[13px] wrap-anywhere">
      Full record: {words.log}
    </p>
  {/if}
  <div class="my-5 flex flex-wrap gap-2">
    <Button size="lg" onclick={onBack}>{backLabel}</Button>
    {@render children?.()}
  </div>
</Page>
