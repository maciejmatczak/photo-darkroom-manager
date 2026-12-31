<!--
  The first screen of the skeleton: the darkroom's totals and devices when
  set up, else what is wrong with each setting. The tree replaces it.
-->
<script lang="ts">
  import { BrushCleaning, Image, Video } from "@lucide/svelte";

  import { Count } from "$blocks/count";
  import { Section } from "$blocks/section";
  import { readDarkroom, readSetup } from "$server/api";

  async function load() {
    const setup = await readSetup();
    return { setup, darkroom: setup.ready ? await readDarkroom() : null };
  }
</script>

<main class="mx-auto max-w-3xl p-6">
  {#await load()}
    <p class="text-muted-foreground">Reading…</p>
  {:then { setup, darkroom }}
    {#if darkroom}
      <Section area="darkroom">
        <div class="flex flex-wrap gap-x-9 gap-y-3">
          <Count icon={Image} value={darkroom.total?.photos ?? 0} label="photos" />
          <Count icon={Video} value={darkroom.total?.videos ?? 0} label="videos" />
          <Count
            icon={BrushCleaning}
            value={darkroom.untidy_total}
            label="untidy files"
          />
        </div>
        <h3 class="mt-5 mb-1 font-semibold">Devices</h3>
        <ul>
          {#each darkroom.children.filter((c) => c.kind === "device") as device (device.path)}
            <li>{device.path}</li>
          {:else}
            <li class="text-muted-foreground">No devices yet.</li>
          {/each}
        </ul>
      </Section>
    {:else}
      <h1 class="mb-3 text-2xl font-semibold">
        {Object.keys(setup.problems).length
          ? "The settings need fixing"
          : "Not set up yet"}
      </h1>
      <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
        {#each Object.entries(setup.problems) as [setting, problem] (setting)}
          <dt class="font-semibold">{setting}</dt>
          <dd>{problem}</dd>
        {/each}
      </dl>
      <p class="mt-3">
        Until the app has a settings screen, set it up in a terminal with
        <code class="bg-muted rounded-sm px-1">darkroom config set</code>, then
        start the app again.
      </p>
    {/if}
  {:catch error}
    <p role="alert" class="text-destructive">{error.message}</p>
  {/await}
</main>
