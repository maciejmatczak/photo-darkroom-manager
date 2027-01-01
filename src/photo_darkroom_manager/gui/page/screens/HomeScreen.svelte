<!--
  Home: reads the settings' state and the darkroom, and shows the tree or one
  batch, or what stands in their way. A refresh keeps the old tree until the
  new one is there, and when reading fails. What the showroom and archive hold
  is asked beside it, so the darkroom never waits for them. The tree and the
  batch stay as they are, hidden, while another screen is shown. Whether
  another program is changing files is asked at reading and when the window
  gets the focus, never in a loop.
-->
<script lang="ts">
  import { RotateCw } from "@lucide/svelte";
  import { tick, untrack } from "svelte";
  import { SvelteMap, SvelteSet } from "svelte/reactivity";

  import { createActing, type Failed } from "$actions/acting";
  import { archive } from "$actions/archive";
  import { publishing } from "$actions/publish";
  import { Session } from "$actions/session.svelte";
  import { tidy } from "$actions/tidy";
  import { AppBar } from "$blocks/app-bar";
  import { Button } from "$blocks/button";
  import { Notice } from "$blocks/notice";
  import BatchScreen from "$screens/BatchScreen.svelte";
  import Runs from "$screens/Runs.svelte";
  import SettingsNotReady from "$screens/SettingsNotReady.svelte";
  import TreeScreen from "$screens/TreeScreen.svelte";
  import * as api from "$server/api";
  import type { FolderWithActions, SetupState } from "$server/types";
  import { foldersDownTo } from "$tree/batch-page";
  import {
    albumSharedWith,
    knownWhereabouts,
    LOOKING,
    type Whereabouts,
  } from "$tree/whereabouts";

  let setup = $state.raw<SetupState>();
  let darkroom = $state.raw<FolderWithActions>();
  let whereabouts = $state.raw<Whereabouts>(LOOKING);
  let reading = $state(false);
  let problem = $state("");

  const publish = publishing((path) => albumSharedWith(whereabouts, path));

  const session = new Session({ tidy, publish, archive }, api, {
    runEnded: (run) => {
      readTree(api.readKeptDarkroom, () => leaveIfGone(run.path));
      lookOutside();
      session.checkOtherRun();
    },
    otherRunEnded: () => read(),
  });

  const nameOf = (path: string) =>
    (darkroom && foldersDownTo(darkroom, path).at(-1)?.name) || path;

  const acting = createActing(
    {
      tidy: (path) => session.openPreview(tidy, path, nameOf(path)),
      publish: (path) => session.openPreview(publish, path, nameOf(path)),
      archive: (path) => session.openPreview(archive, path, nameOf(path)),
      open: api.openFolder,
      cull: api.cullFolder,
      edit: api.editFolder,
      open_album: api.openAlbum,
      open_archive: api.openArchiveFolder,
    },
    new SvelteMap<string, Failed>(),
    new SvelteSet<string>(),
  );

  const words = (error: unknown) =>
    error instanceof Error ? error.message : String(error);

  let latestLook = 0;

  async function lookOutside() {
    const look = ++latestLook;
    let found: Whereabouts;
    try {
      found = knownWhereabouts(await api.readWhereabouts());
    } catch (error) {
      found = { state: "failed", reason: words(error) };
    }
    // A slow answer must not replace a newer one.
    if (look === latestLook) whereabouts = found;
  }

  let latestTree = 0;

  /**
   * Takes in a tree; a slow answer must not replace a newer one. *then* runs
   * before the new tree is drawn.
   */
  async function readTree(
    request: () => Promise<FolderWithActions>,
    then: () => void = () => {},
  ) {
    const asked = ++latestTree;
    try {
      const found = await request();
      if (asked === latestTree) {
        darkroom = found;
        then();
      }
      problem = "";
    } catch (error) {
      problem = words(error);
    }
  }

  async function read() {
    if (reading) return;
    reading = true;
    try {
      const state = await api.readSetup();
      if (state.ready) {
        lookOutside();
        session.checkOtherRun();
        const asked = ++latestTree;
        const found = await api.readDarkroom();
        if (asked === latestTree) darkroom = found;
      } else if (darkroom) {
        const reasons = Object.entries(state.problems).map((p) => p.join(": "));
        throw new Error(reasons.join("; ") || "The app is not set up.");
      }
      setup = state;
      problem = "";
    } catch (error) {
      problem = words(error);
    } finally {
      reading = false;
    }
  }
  read();

  $effect(() => api.followRun((state) => session.receive(state)));

  const lock = $derived(session.lockReason());

  // Another screen hides the tree or the batch; coming back finds them as
  // they were left: as far down, and on the button that was used.
  let away: { scroll: number; focused: Element | null } | undefined;

  $effect.pre(() => {
    const view = session.view;
    untrack(() => {
      if (view !== "home") away ??= { scroll: scrollY, focused: document.activeElement };
    });
  });

  $effect(() => {
    const view = session.view;
    untrack(() => {
      if (view !== "home") {
        scrollTo(0, 0);
      } else if (away) {
        const { scroll, focused } = away;
        away = undefined;
        scrollTo(0, scroll);
        if (focused instanceof HTMLElement && focused.isConnected) {
          focused.focus({ preventScroll: true });
        }
      }
    });
  });

  let batchPath = $state<string | null>(null);
  // Where the tree was when a batch was opened: how far down, and where the
  // clicked name stood.
  let left: { scroll: number; name: HTMLElement; top: number } | undefined;

  async function openBatch(path: string, name: HTMLElement) {
    left = { scroll: scrollY, name, top: name.getBoundingClientRect().top };
    batchPath = path;
    await tick();
    scrollTo(0, 0);
  }

  /**
   * A run of this window took the batch on show out of the darkroom: back to
   * the tree, as it was left.
   */
  function leaveIfGone(path: string) {
    if (path === batchPath && darkroom && !foldersDownTo(darkroom, path).length) {
      backToTree();
    }
  }

  async function backToTree() {
    if (batchPath === null) return;
    batchPath = null;
    await tick();
    if (!left) return;
    const { scroll, name, top } = left;
    scrollTo(0, scroll);
    if (!name.isConnected) {
      // The batch is gone: the keyboard goes on from the line that says so.
      document
        .querySelector<HTMLElement>('section[aria-label="Run"] button')
        ?.focus({ preventScroll: true });
      return;
    }
    name.focus({ preventScroll: true });
    // Rows that were not laid out may have had their height guessed.
    requestAnimationFrame(() => {
      scrollBy(0, name.getBoundingClientRect().top - top);
    });
  }
</script>

<svelte:window onfocus={() => setup?.ready && session.checkOtherRun()} />

{#if darkroom}
  <div hidden={session.view !== "home"}>
    <div hidden={batchPath !== null}>
      <TreeScreen
        {darkroom}
        {reading}
        {problem}
        {whereabouts}
        {acting}
        {lock}
        onRefresh={read}
        onOpenBatch={openBatch}
      />
    </div>
    {#if batchPath !== null}
      <BatchScreen
        {darkroom}
        path={batchPath}
        {reading}
        {problem}
        {whereabouts}
        {acting}
        {lock}
        active={session.view === "home"}
        onRefresh={read}
        onBack={backToTree}
      />
    {/if}
  </div>
{:else if setup && !setup.ready}
  <SettingsNotReady {setup} {reading} {problem} onRefresh={read} />
{:else if session.view === "home"}
  <AppBar actions={[]} />
  {#if reading}
    <Notice>Reading the darkroom…</Notice>
  {:else}
    <Notice title="The darkroom could not be read" problem>
      <p>{problem}</p>
      <Button variant="outline" onclick={read}><RotateCw />Try again</Button>
    </Notice>
  {/if}
{/if}
<Runs
  {session}
  {acting}
  onCheckAgain={read}
  backLabel={batchPath === null ? "Back to the darkroom" : "Back to the batch"}
/>
