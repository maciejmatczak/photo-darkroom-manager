<!--
  Everything a run adds to the window: its screens, the bar, what a screen
  reader is told, and the question on closing. It draws what the session
  holds and decides nothing.
-->
<script lang="ts">
  import { FolderAction } from "$blocks/action";
  import { AppBar } from "$blocks/app-bar";
  import { Button } from "$blocks/button";
  import { Dialog } from "$blocks/dialog";
  import { Progress } from "$blocks/progress";
  import { RunBar } from "$blocks/run-bar";
  import {
    announcement,
    closingQuestion,
    runProgress,
    stopWords,
  } from "$actions/run-words";
  import type { Acting } from "$actions/acting";
  import { openButton } from "$actions/changing";
  import type { Session } from "$actions/session.svelte";
  import PreviewScreen from "$screens/PreviewScreen.svelte";
  import ResultScreen from "$screens/ResultScreen.svelte";
  import RunScreen from "$screens/RunScreen.svelte";

  let {
    session,
    acting,
    backLabel,
    onCheckAgain,
    made = "",
    onCloseMade,
  }: {
    session: Session;
    acting: Acting;
    /** Where leaving a result goes: the darkroom or the batch. */
    backLabel: string;
    /** Read everything again, and ask whether the other run is over. */
    onCheckAgain: () => void;
    /** The line about a batch that was just created or renamed. */
    made?: string;
    onCloseMade: () => void;
  } = $props();

  const run = $derived(session.run);
  const action = $derived(session.action);
  const result = $derived(
    run && action && !session.running ? action.result(run) : undefined,
  );
  /** The run on the result screen, and its words. */
  const shown = $derived.by(() => {
    const job = session.view === "result" ? session.resultRun : null;
    return job && { job, words: session.actions[job.kind].result(job) };
  });
  // Worked out once for each change: a preview may hold thousands of clashes.
  const preview = $derived(session.previewed?.preview.words);

  /** The area whose colour an opened folder's button has. */
  const AREAS = {
    open: "var(--darkroom)",
    open_album: "var(--showroom)",
    open_archive: "var(--archive)",
  };
  const said = $derived(
    run && action && session.running
      ? announcement(action.name, run)
      : session.notice || (run ? (result?.line ?? "") : made),
  );
</script>

<p class="sr-only" aria-live="polite">
  {session.other && !session.running ? session.lockReason() : said}
</p>

<!-- The settings bring their own bar: it has to be above them. -->
{#if session.view !== "home" && session.view !== "settings"}
  <AppBar actions={[]} />
{/if}

{#if session.view === "preview" && session.previewed && preview}
  {#key session.previewed}
    <PreviewScreen
      words={preview}
      note={session.previewNote}
      lock={session.starting ? "" : session.lockReason()}
      starting={session.starting}
      choice={session.choice}
      problem={session.startProblem}
      onStart={(choice) => session.start(choice)}
      onDismiss={() => (session.startProblem = undefined)}
      onBack={() => session.leave()}
    />
  {/key}
{:else if session.view === "run"}
  {#if run && action}
    <RunScreen
      title="{action.doing} {run.name}"
      ends={action.ends(run)}
      {run}
      onStop={() => session.stop()}
      onBack={() => session.leave()}
    />
  {/if}
{:else if shown}
  <ResultScreen words={shown.words} {backLabel} onBack={() => session.leave()}>
    {#each shown.words.opens as open (open.action)}
      <div style:--area={AREAS[open.action]}>
        <FolderAction
          button={openButton(open, shown.job.name)}
          {acting}
          size="large"
        />
      </div>
    {/each}
  </ResultScreen>
{/if}

{#if session.other && !session.running && session.view !== "run"}
  <!-- Before anything is clicked, and however far the tree is scrolled. -->
  <RunBar
    kind="trouble"
    title={session.lockReason()}
    detail="Changing files waits until it ends."
  >
    {#snippet buttons()}
      <Button variant="outline" onclick={onCheckAgain}>Check again</Button>
    {/snippet}
  </RunBar>
{:else if session.bar && run && action && session.running}
  <RunBar
    kind="running"
    title="{action.doing} {run.name}"
    detail={run.stopping ? stopWords(run).stopping : runProgress(run)}
  >
    {#if run.phase !== "checking"}
      <Progress
        done={run.done}
        total={run.total}
        label="{action.doing} {run.name}"
        bar
      />
    {/if}
    {#snippet buttons()}
      <Button variant="outline" onclick={() => session.show()}>Show</Button>
      {#if !run.stopping}
        <Button variant="outline" onclick={() => session.stop()}>Stop</Button>
      {/if}
    {/snippet}
  </RunBar>
{:else if session.notice && session.view !== "run" && session.view !== "result"}
  <RunBar
    kind={session.noticeIsTrouble ? "trouble" : "stopped"}
    title={session.notice}
  >
    {#snippet buttons()}
      <Button variant="ghost" onclick={() => (session.notice = "")}>Close</Button>
    {/snippet}
  </RunBar>
{:else if session.bar && result}
  <RunBar kind={result.clean ? "done" : "trouble"} title={result.line}>
    {#snippet buttons()}
      <Button variant="outline" onclick={() => session.show()}>
        {result.clean ? "Show report" : "Show"}
      </Button>
      <Button variant="ghost" onclick={() => session.dismiss()}>Close</Button>
    {/snippet}
  </RunBar>
{:else if made && session.view === "home"}
  <RunBar kind="done" title={made}>
    {#snippet buttons()}
      <Button variant="ghost" onclick={onCloseMade}>Close</Button>
    {/snippet}
  </RunBar>
{/if}

{#if session.closing === "asking" && run && action}
  <Dialog
    title={closingQuestion(action.name, run)}
    onEscape={() => session.answerClosing("keep")}
  >
    <div class="flex flex-wrap justify-end gap-2">
      <Button variant="outline" onclick={() => session.answerClosing("keep")}>
        Keep running
      </Button>
      <Button onclick={() => session.answerClosing("stop")}>
        Stop and close
      </Button>
    </div>
  </Dialog>
{:else if session.closing === "stopping"}
  <Dialog title="Stopping after this file…">
    <p class="text-muted-foreground">The window closes when the file is done.</p>
  </Dialog>
{/if}
