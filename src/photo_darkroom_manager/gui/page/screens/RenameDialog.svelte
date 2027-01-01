<!-- The dialog of rename: the devices it covers, and the date and the title. -->
<script lang="ts">
  import type { NameDialog } from "$actions/name-dialog.svelte";
  import type { RenameFields } from "$actions/rename";

  import DateAndTitle from "./DateAndTitle.svelte";
  import NamingFrame from "./NamingFrame.svelte";

  let {
    model,
    lock,
    onClose,
  }: {
    model: NameDialog<RenameFields>;
    lock: string;
    onClose: () => void;
  } = $props();
</script>

<NamingFrame {model} {lock} {onClose}>
  <div>
    <span class="mb-1 block text-sm font-semibold">Devices</span>
    <p class="wrap-anywhere">{model.fields.devices || "None yet"}</p>
  </div>
  <DateAndTitle {model} focus />
</NamingFrame>
