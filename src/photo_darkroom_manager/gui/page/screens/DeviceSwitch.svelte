<!-- Which device's folders the tree shows: all of them, or one's. -->
<script lang="ts">
  import { Button } from "$blocks/button";

  let {
    devices,
    device,
    busy = false,
    onDevice,
  }: {
    devices: string[];
    /** The one chosen; `null`: all. */
    device: string | null;
    /** What it shows is still on its way. */
    busy?: boolean;
    onDevice: (device: string | null) => void;
  } = $props();

  const choices = $derived([
    { value: null, label: "All devices" },
    ...devices.map((name) => ({ value: name, label: name })),
  ]);
</script>

<div
  role="group"
  aria-label="Devices to show"
  class="bg-muted flex flex-wrap gap-1 rounded-lg p-1"
>
  {#each choices as { value, label } (value)}
    <Button
      variant={device === value ? "default" : "ghost"}
      size="sm"
      aria-pressed={device === value}
      aria-busy={busy && device === value}
      class={busy && device === value ? "animate-pulse" : ""}
      onclick={() => onDevice(value)}
    >
      {label}
    </Button>
  {/each}
</div>
