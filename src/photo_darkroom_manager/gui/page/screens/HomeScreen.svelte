<!--
  Home: reads the settings' state and the darkroom, and shows the tree, or
  what stands in its way. A refresh keeps the old tree until the new one is
  there, and when reading fails.
-->
<script lang="ts">
  import { RotateCw } from "@lucide/svelte";

  import { AppBar } from "$blocks/app-bar";
  import { Button } from "$blocks/button";
  import { Notice } from "$blocks/notice";
  import SettingsNotReady from "$screens/SettingsNotReady.svelte";
  import TreeScreen from "$screens/TreeScreen.svelte";
  import { readDarkroom, readSetup } from "$server/api";
  import type { FolderWithActions, SetupState } from "$server/types";

  let setup = $state.raw<SetupState>();
  let darkroom = $state.raw<FolderWithActions>();
  let reading = $state(false);
  let problem = $state("");

  async function read() {
    if (reading) return;
    reading = true;
    try {
      const state = await readSetup();
      if (state.ready) darkroom = await readDarkroom();
      else if (darkroom) {
        const reasons = Object.entries(state.problems).map((p) => p.join(": "));
        throw new Error(reasons.join("; ") || "The app is not set up.");
      }
      setup = state;
      problem = "";
    } catch (error) {
      problem = error instanceof Error ? error.message : String(error);
    } finally {
      reading = false;
    }
  }
  read();
</script>

{#if darkroom}
  <TreeScreen {darkroom} {reading} {problem} onRefresh={read} />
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
