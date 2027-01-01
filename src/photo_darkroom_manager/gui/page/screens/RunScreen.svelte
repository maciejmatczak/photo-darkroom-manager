<!--
  While a run goes on: the count, the file finished last, the files as tiles,
  and the stop. Leaving the screen does not stop the run.
-->
<script lang="ts">
  import { Square } from "@lucide/svelte";

  import { Button } from "$blocks/button";
  import { Ends } from "$blocks/ends";
  import { Page } from "$blocks/page";
  import { Progress } from "$blocks/progress";
  import { progressWords } from "$actions/run-words";
  import type { Ends as EndsWords } from "$actions/changing";

  let {
    title,
    ends,
    done,
    total,
    current,
    stopping,
    onStop,
    onBack,
  }: {
    title: string;
    ends: EndsWords;
    done: number;
    total: number;
    current: string | null;
    stopping: boolean;
    onStop: () => void;
    onBack: () => void;
  } = $props();
</script>

<Page {title} {onBack}>
  <Ends {ends} count={progressWords(done, total)} />
  <Progress {done} {total} label={title} />
  <p class="text-muted-foreground my-3 min-h-6 wrap-anywhere">
    {current ? `Done: ${current}` : ""}
  </p>
  <Button
    variant="outline"
    size="lg"
    aria-disabled={stopping || undefined}
    class="aria-disabled:cursor-default aria-disabled:opacity-40"
    onclick={() => !stopping && onStop()}
  >
    <Square aria-hidden="true" />
    {stopping ? "Stopping after this file…" : "Stop after this file"}
  </Button>
  <p class="text-muted-foreground mt-3">
    You can leave this screen. The run goes on.
  </p>
</Page>
