<!--
  What is wrong with each setting, until the app has a settings screen.
-->
<script lang="ts">
  import { AppBar } from "$blocks/app-bar";
  import { Notice } from "$blocks/notice";
  import { Section } from "$blocks/section";
  import { refreshAction } from "$screens/refresh-action";
  import type { SetupState } from "$server/types";

  let {
    setup,
    reading,
    problem,
    onRefresh,
  }: {
    setup: SetupState;
    reading: boolean;
    problem: string;
    onRefresh: () => void;
  } = $props();

  const problems = $derived(Object.entries(setup.problems));
</script>

<AppBar actions={[refreshAction(reading, onRefresh)]} />
{#if problem}
  <Notice title="Reading failed" problem><p>{problem}</p></Notice>
{/if}
<main class="mx-auto grid max-w-3xl gap-4 p-6">
  <h2 class="text-2xl font-semibold">
    {problems.length ? "The settings need fixing" : "Not set up yet"}
  </h2>
  {#if problems.length}
    <Section area="darkroom">
      <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
        {#each problems as [setting, reason] (setting)}
          <dt class="font-semibold">{setting}</dt>
          <dd class="wrap-anywhere">{reason}</dd>
        {/each}
      </dl>
    </Section>
  {/if}
  <p>
    Until the app has a settings screen, set it up in a terminal with
    <code>darkroom config set</code>, then press Refresh.
  </p>
</main>
