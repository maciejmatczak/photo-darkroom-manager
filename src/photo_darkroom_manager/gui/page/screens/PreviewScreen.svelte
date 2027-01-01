<!--
  Before a change: from where to where, how much, the clashes and what is left
  alone, and one button that names what it does. It is given words and knows no
  action.
-->
<script lang="ts">
  import { Button } from "$blocks/button";
  import { Ends } from "$blocks/ends";
  import { ListedItems } from "$blocks/listed";
  import { Notice } from "$blocks/notice";
  import { Page } from "$blocks/page";
  import { ProblemNote } from "$blocks/problem-note";
  import type { PreviewWords } from "$actions/changing";
  import type { Problem } from "$actions/problem-words";

  let {
    words,
    note = "",
    lock = "",
    starting = false,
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
    /** Why the last start did not happen. */
    problem?: Problem;
    onStart: (choice: string) => void;
    onDismiss: () => void;
    onBack: () => void;
  } = $props();

  let choice = $state<string>();
  // The first is preselected, also when the preview is replaced.
  const chosen = $derived(
    words.choices.some((c) => c.value === choice)
      ? (choice as string)
      : (words.choices[0]?.value ?? "stop"),
  );

  let button = $state<HTMLElement | null>(null);
</script>

<Page title={words.title} {onBack}>
  {#if note}
    <Notice title="The preview is new"><p>{note}</p></Notice>
  {/if}
  <Ends ends={words} counted={words.count ?? undefined} />
  {#if words.nothing}
    <p class="my-4 text-lg">{words.nothing}</p>
  {/if}
  {#if words.clashes}
    <ListedItems title={words.clashes.title} items={words.clashes.items} warning />
  {/if}
  {#if words.leftAlone.length}
    <ListedItems title="Left alone" items={words.leftAlone} warning />
  {/if}
  {#if words.choices.length}
    <fieldset class="my-4">
      <legend class="sr-only">What to do with the clashes</legend>
      {#each words.choices as { value, label } (value)}
        <label class="flex items-center gap-2 py-1">
          <input
            type="radio"
            name="clashes"
            class="accent-darkroom"
            {value}
            checked={value === chosen}
            onchange={() => (choice = value)}
          />
          {label}
        </label>
      {/each}
    </fieldset>
  {/if}
  {#if lock}
    <p class="text-muted-foreground my-3" role="status">{lock}</p>
  {/if}
  <div class="my-5 flex flex-wrap gap-2">
    {#if words.start}
      <Button
        bind:ref={button}
        size="lg"
        aria-disabled={starting || !!lock || undefined}
        aria-busy={starting || undefined}
        class="aria-disabled:cursor-default aria-disabled:opacity-40"
        onclick={() => !starting && !lock && onStart(chosen)}
      >
        {starting ? "Starting…" : words.start}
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
      {words.start ? "Cancel" : "Close"}
    </Button>
  </div>
</Page>
