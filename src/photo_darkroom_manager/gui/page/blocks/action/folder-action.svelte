<!--
  An action button wired to one folder: busy, problem and click come from
  *acting*.
-->
<script lang="ts">
  import type { Acting, WorkingAction } from "$actions/acting";
  import type { RowButton } from "$tree/buttons";

  import ActionButton from "./action-button.svelte";

  let {
    button,
    acting,
    size,
  }: {
    button: RowButton;
    acting: Acting;
    size?: "row" | "large";
  } = $props();

  const path = $derived(button.path);
  // Every button of a folder is an action of *acting*.
  const action = $derived(button.action as WorkingAction);
</script>

<ActionButton
  {button}
  {size}
  busy={acting.busy(path, action)}
  problem={acting.problem(path, action)}
  onRun={() => acting.run(path, action)}
  onDismiss={() => acting.dismiss(path)}
/>
