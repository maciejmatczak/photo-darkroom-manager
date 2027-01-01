<!--
  Home: reads the settings' state and the darkroom, and shows the tree or one
  batch, or what stands in their way. A refresh keeps the old tree until the
  new one is there, and when reading fails. What the showroom and archive hold
  is asked beside it, so the darkroom never waits for them. The tree stays as
  it is, hidden, while a batch is shown.
-->
<script lang="ts">
  import { RotateCw } from "@lucide/svelte";
  import { tick } from "svelte";
  import { SvelteMap, SvelteSet } from "svelte/reactivity";

  import { createActing, type Failed } from "$actions/acting";
  import { AppBar } from "$blocks/app-bar";
  import { Button } from "$blocks/button";
  import { Notice } from "$blocks/notice";
  import BatchScreen from "$screens/BatchScreen.svelte";
  import SettingsNotReady from "$screens/SettingsNotReady.svelte";
  import TreeScreen from "$screens/TreeScreen.svelte";
  import * as api from "$server/api";
  import type { FolderWithActions, SetupState } from "$server/types";
  import {
    knownWhereabouts,
    LOOKING,
    type Whereabouts,
  } from "$tree/whereabouts";

  let setup = $state.raw<SetupState>();
  let darkroom = $state.raw<FolderWithActions>();
  let whereabouts = $state.raw<Whereabouts>(LOOKING);
  let reading = $state(false);
  let problem = $state("");

  const acting = createActing(
    {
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

  async function read() {
    if (reading) return;
    reading = true;
    try {
      const state = await api.readSetup();
      if (state.ready) {
        lookOutside();
        darkroom = await api.readDarkroom();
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

  async function backToTree() {
    if (batchPath === null) return;
    batchPath = null;
    await tick();
    if (!left) return;
    const { scroll, name, top } = left;
    scrollTo(0, scroll);
    if (!name.isConnected) return;
    name.focus({ preventScroll: true });
    // Rows that were not laid out may have had their height guessed.
    requestAnimationFrame(() => {
      scrollBy(0, name.getBoundingClientRect().top - top);
    });
  }
</script>

{#if darkroom}
  <div hidden={batchPath !== null}>
    <TreeScreen
      {darkroom}
      {reading}
      {problem}
      {whereabouts}
      {acting}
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
      onRefresh={read}
      onBack={backToTree}
    />
  {/if}
{:else if setup && !setup.ready}
  <SettingsNotReady {setup} {reading} {problem} onRefresh={read} />
{:else}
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
