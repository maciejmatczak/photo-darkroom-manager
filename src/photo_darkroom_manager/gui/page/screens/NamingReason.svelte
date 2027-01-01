<!-- Why a field, or the path, cannot be as it is; nothing when it can. -->
<script lang="ts" generics="F extends Fields">
  import type { Field, Fields, NameDialog } from "$actions/name-dialog.svelte";

  let { model, at }: { model: NameDialog<F>; at: Field | "path" } = $props();
</script>

{#if model.reasonAt(at)}
  <p id="name-{at}-reason" class="text-destructive mt-1 text-[13px]" role="alert">
    {model.reasonAt(at)}
  </p>
{/if}
