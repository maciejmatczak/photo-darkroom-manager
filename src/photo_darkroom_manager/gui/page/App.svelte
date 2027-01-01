<!-- Which screen shows, and the one tooltip. -->
<script lang="ts">
  import { IconSprite } from "$blocks/icon";
  import { Tooltip } from "$blocks/tooltip";
  import BlocksScreen from "$screens/BlocksScreen.svelte";
  import HomeScreen from "$screens/HomeScreen.svelte";

  let address = $state(location.hash);
</script>

<svelte:window onhashchange={() => (address = location.hash)} />

{#if address === "#blocks"}
  <BlocksScreen />
{:else}
  <HomeScreen />
{/if}
<Tooltip />
<IconSprite />
