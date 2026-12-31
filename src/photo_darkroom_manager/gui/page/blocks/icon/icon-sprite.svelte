<!--
  Draws each repeated icon once, for Icon to point at; put it on the page
  once. A big tree shows thousands, and a component for each is slow.
-->
<script lang="ts">
  import { ICONS } from "./icons";
</script>

<svg class="hidden" aria-hidden="true">
  {#each Object.entries(ICONS) as [name, Drawing] (name)}
    <symbol id="icon-{name}" viewBox="0 0 24 24"><Drawing /></symbol>
  {/each}
</svg>
