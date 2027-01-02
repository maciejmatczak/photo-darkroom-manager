<!--
  While a run goes on: the count, the file being moved, the files as tiles,
  and the stop. While it checks the files there is no count yet. Leaving the
  screen does not stop the run.
-->
<script lang="ts">
  import { Square } from "@lucide/svelte";

  import { Button } from "$blocks/button";
  import { Ends } from "$blocks/ends";
  import { Page } from "$blocks/page";
  import { Progress } from "$blocks/progress";
  import { runProgress, stopWords } from "$actions/run-words";
  import type { Ends as EndsWords, Run } from "$actions/changing";

  let {
    title,
    ends,
    run,
    onStop,
    onBack,
  }: {
    title: string;
    ends: EndsWords;
    run: Run;
    onStop: () => void;
    onBack: () => void;
  } = $props();

  const words = $derived(stopWords(run));
</script>

<Page {title} {onBack}>
  <Ends {ends} count={runProgress(run)} />
  {#if run.phase !== "checking"}
    <Progress done={run.done} total={run.total} label={title} />
  {/if}
  <p class="text-muted-foreground my-3 min-h-6 wrap-anywhere">
    {run.current ? `Moving: ${run.current}` : ""}
  </p>
  <Button
    variant="outline"
    size="lg"
    aria-disabled={run.stopping || undefined}
    class="aria-disabled:cursor-default aria-disabled:opacity-40"
    onclick={() => !run.stopping && onStop()}
  >
    <Square aria-hidden="true" />
    {run.stopping ? words.stopping : words.stop}
  </Button>
  <p class="text-muted-foreground mt-3">
    You can leave this screen. The run goes on.
  </p>
</Page>
