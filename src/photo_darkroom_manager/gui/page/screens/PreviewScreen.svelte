<!--
  Before a change: from where to where, how much, the clashes and what is left
  alone, and one button that names what it does. A choice that loses something
  for good says so, and its button looks different. It is given words and knows
  no action.
-->
<script lang="ts">
  import { TriangleAlert } from "@lucide/svelte";
  import { untrack } from "svelte";

  import { Button } from "$blocks/button";
  import { Ends } from "$blocks/ends";
  import { ListedItems } from "$blocks/listed";
  import { Notice } from "$blocks/notice";
  import { Page } from "$blocks/page";
  import { ProblemNote } from "$blocks/problem-note";
  import { Compare } from "$blocks/compare";
  import { chosenWords, type PreviewWords } from "$actions/changing";
  import type { Problem } from "$actions/problem-words";

  let {
    words,
    note = "",
    lock = "",
    starting = false,
    choice,
    problem,
    onStart,
    onDismiss,
    onBack,
  }: {
    words: PreviewWords;
    /** Said above everything: why this preview is not the first. */
    note?: string;
    /** Why a run may not start now. */
    lock?: string;
    starting?: boolean;
    /** Picked when the screen opens, as when it was left. */
    choice?: string;
    /** Why the last start did not happen. */
    problem?: Problem;
    onStart: (choice: string) => void;
    onDismiss: () => void;
    onBack: () => void;
  } = $props();

  let picked = $state(untrack(() => choice));
  // The first is preselected, also when the preview is replaced.
  const chosen = $derived(chosenWords(words, picked));

  let button = $state<HTMLElement | null>(null);
</script>

<Page title={words.title} {onBack}>
  {#if note}
    <Notice title="The preview is new"><p>{note}</p></Notice>
  {/if}
  <Ends ends={words} counted={chosen.count ?? undefined} />
  {#each words.notes ?? [] as line (line)}
    <p class="my-2">{line}</p>
  {/each}
  {#if words.clashes}
    <ListedItems title={words.clashes.title} items={words.clashes.items} warning />
  {/if}
  {#if words.pairs}
    <Compare title={words.pairs.title} items={words.pairs.items} />
  {/if}
  {#each words.more ?? [] as { title, items } (title)}
    <ListedItems {title} {items} warning />
  {/each}
  {#if words.leftAlone.length}
    <ListedItems title="Left alone" items={words.leftAlone} warning />
  {/if}
  {#if words.choices.length}
    <fieldset class="my-4">
      <legend class="sr-only">What to do with the clashes</legend>
      {#each words.choices as { value, label, detail, danger } (value)}
        <label class="flex items-start gap-2 py-1">
          <input
            type="radio"
            name="clashes"
            class="accent-darkroom mt-1"
            {value}
            checked={value === chosen.value}
            onchange={() => (picked = value)}
          />
          <span>
            {label}
            {#if detail}
              <span
                class={[
                  "block text-[13px]",
                  danger ? "text-destructive font-semibold" : "text-muted-foreground",
                ]}
              >
                {detail}
              </span>
            {/if}
          </span>
        </label>
      {/each}
    </fieldset>
  {/if}
  {#each words.warnings ?? [] as warning (warning)}
    <p class="text-darkroom my-3 flex items-start gap-2 font-semibold">
      <TriangleAlert class="mt-0.5 size-4.5 flex-none" aria-hidden="true" />
      {warning}
    </p>
  {/each}
  {#if chosen.nothing}
    <p class="my-4 text-lg" role="status">{chosen.nothing}</p>
  {/if}
  {#if lock}
    <p class="text-muted-foreground my-3" role="status">{lock}</p>
  {/if}
  <div class="my-5 flex flex-wrap gap-2">
    {#if chosen.start}
      <Button
        bind:ref={button}
        size="lg"
        aria-disabled={starting || !!lock || undefined}
        aria-busy={starting || undefined}
        class={[
          "h-auto min-h-10 whitespace-normal aria-disabled:cursor-default",
          "aria-disabled:opacity-40",
          chosen.danger && "bg-destructive text-on-area hover:bg-destructive/85",
        ]}
        onclick={() => !starting && !lock && onStart(chosen.value)}
      >
        {#if chosen.danger}<TriangleAlert aria-hidden="true" />{/if}
        {starting ? "Starting…" : chosen.start}
      </Button>
      {#if problem && button}
        <ProblemNote
          anchor={button}
          title={problem.title}
          message={problem.message}
          {onDismiss}
        />
      {/if}
    {/if}
    <Button variant="outline" size="lg" onclick={onBack}>
      {chosen.possible ? "Cancel" : "Close"}
    </Button>
  </div>
</Page>
