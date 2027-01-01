<!--
  Pairs of files that want one name, each side with what is known about it and
  a button that opens it. Pairs out of sight are not laid out, so thousands
  stay usable. What did not open is said at its button.
-->
<script lang="ts">
  import { Eye, TriangleAlert } from "@lucide/svelte";

  import { ProblemNote } from "$blocks/problem-note";
  import type { Pair, Side } from "$actions/changing";
  import { problemOf, type Problem } from "$actions/problem-words";

  let { title, items }: { title: string; items: Pair[] } = $props();

  let failed = $state.raw<{ at: HTMLElement; problem: Problem }>();

  async function open(side: Side, at: HTMLElement) {
    failed = undefined;
    try {
      await side.open();
    } catch (error) {
      failed = { at, problem: problemOf(error) };
    }
  }
</script>

<section class="my-4">
  <h3 class="text-darkroom mb-2 flex items-center gap-2 font-semibold">
    <TriangleAlert class="size-4.5" aria-hidden="true" />
    {title}
  </h3>
  <ul class="grid gap-3">
    {#each items as { name, compared, sides }, place (place)}
      <li
        class="rounded-xl border p-3 [content-visibility:auto]
          [contain-intrinsic-size:auto_190px]"
      >
        <h4 class="font-semibold wrap-anywhere">{name}</h4>
        <p class="text-muted-foreground mb-2 text-[13px]">{compared}</p>
        <div class="grid grid-cols-2 gap-3">
          {#each sides as side (side.title)}
            <div class="bg-muted min-w-0 rounded-lg p-3 text-[14px]">
              <b class="block">{side.title}</b>
              {#each side.facts as fact (fact)}
                <span class="block wrap-anywhere">{fact}</span>
              {/each}
              <button
                type="button"
                class="bg-background hover:bg-accent focus-visible:outline-ring
                  mt-2 inline-flex h-8 items-center gap-1.5 rounded-md border
                  px-3 text-[13px] outline-none focus-visible:outline-2"
                aria-label={side.openName}
                onclick={(event) => open(side, event.currentTarget)}
              >
                <Eye class="size-4" aria-hidden="true" />Open
              </button>
            </div>
          {/each}
        </div>
      </li>
    {/each}
  </ul>
  {#if failed}
    <ProblemNote
      anchor={failed.at}
      title={failed.problem.title}
      message={failed.problem.message}
      onDismiss={() => (failed = undefined)}
    />
  {/if}
</section>
