<!--
  One button of a row, in the colour of the column it is in. A filled button
  has files waiting; a faded one has nothing to do, and can still be focused
  to read why. None of them acts yet.
-->
<script lang="ts">
  import { Icon, type IconName } from "$blocks/icon";
  import { NUMBER } from "$blocks/utils";
  import type { RowButton } from "$tree/buttons";

  let { button }: { button: RowButton } = $props();

  const ICONS: Record<RowButton["action"], IconName> = {
    open: "folder",
    rename: "rename",
    tidy: "tidy",
    cull: "cull",
    edit: "edit",
    new_batch: "new",
    publish: "upload",
    archive: "archive",
  };

  // Tidy and publish keep their width, so that the buttons of rows line up.
  const WIDTHS: Partial<Record<RowButton["action"], string>> = {
    tidy: "min-w-25 justify-start max-wide:min-w-16",
    publish: "min-w-27 justify-start max-wide:min-w-16",
  };

</script>

<button
  type="button"
  class={[
    "inline-flex h-8 flex-none items-center gap-1.5 rounded-md border text-[13px]",
    "whitespace-nowrap outline-none focus-visible:outline-2",
    "focus-visible:outline-offset-1 focus-visible:outline-(--area)",
    button.iconOnly
      ? "w-8 justify-center border-transparent hover:bg-(--area)/22"
      : "text-foreground px-2.25 max-wide:px-2",
    button.state === "due" &&
      "border-(--area) bg-(--area) text-on-area! font-semibold hover:opacity-88",
    button.state !== "due" && !button.iconOnly && "border-(--area)/38 bg-background",
    button.state === "outline" && !button.iconOnly && "hover:bg-(--area)/22",
    button.state === "faded" && "cursor-default opacity-30 focus-visible:opacity-80",
    WIDTHS[button.action],
  ]}
  data-tooltip={button.tooltip}
  aria-label={button.files ? `${button.name}, ${button.files} files` : button.name}
  aria-disabled={button.state === "faded" || undefined}
>
  <Icon
    name={ICONS[button.action]}
    class={["size-4", button.state !== "due" && "text-(--area)"]}
  />
  {#if !button.iconOnly}
    <span class={button.action === "new_batch" ? "" : "max-wide:hidden"}>
      {button.label}
    </span>
  {/if}
  {#if button.files}
    <span class="tabular-nums">{NUMBER.format(button.files)}</span>
  {/if}
</button>
