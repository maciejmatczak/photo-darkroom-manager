<!--
  One button that acts on a folder, in the colour of its area. A filled button
  has something waiting; a faded one cannot act, and can still be focused to
  read why. While its program starts, or while it is being found out whether
  it can act, its icon pulses and its size stays. "row" fits a tree row;
  "large" always has its word. What did not happen is said in a note at the
  button.
-->
<script lang="ts">
  import { Icon, type IconName } from "$blocks/icon";
  import { ProblemNote } from "$blocks/problem-note";
  import { NUMBER } from "$blocks/utils";
  import type { Problem } from "$actions/problem-words";
  import type { RowButton } from "$tree/buttons";

  let {
    button,
    size = "row",
    busy = false,
    problem,
    onRun,
    onDismiss,
  }: {
    button: RowButton;
    size?: "row" | "large";
    busy?: boolean;
    problem?: Problem;
    onRun?: () => void;
    onDismiss?: () => void;
  } = $props();

  const ICONS: Record<RowButton["action"], IconName> = {
    open: "folder",
    rename: "rename",
    tidy: "tidy",
    cull: "cull",
    edit: "edit",
    new_batch: "new",
    add_device: "new",
    publish: "upload",
    archive: "archive",
    open_album: "folder",
    open_archive: "folder",
  };

  // Tidy and publish keep their width, so that the buttons of rows line up.
  const WIDTHS: Partial<Record<RowButton["action"], string>> = {
    tidy: "min-w-25 justify-start max-wide:min-w-16",
    publish: "min-w-27 justify-start max-wide:min-w-16",
  };

  const large = $derived(size === "large");
  const iconOnly = $derived(button.iconOnly && !large);
  const unable = $derived(
    button.state === "faded" || button.state === "looking",
  );

  let element = $state<HTMLButtonElement>();

  function click() {
    if (!unable && !busy) onRun?.();
  }
</script>

<button
  bind:this={element}
  type="button"
  class={[
    "inline-flex flex-none items-center gap-1.5 rounded-md border",
    large ? "h-10.5 px-3.5 text-[15px]" : "h-8 text-[13px]",
    "whitespace-nowrap outline-none focus-visible:outline-2",
    "focus-visible:outline-offset-1 focus-visible:outline-(--area)",
    iconOnly && "w-8 justify-center border-transparent hover:bg-(--area)/22",
    !iconOnly && "text-foreground",
    !iconOnly && !large && "px-2.25 max-wide:px-2",
    button.state === "due" &&
      "border-(--area) bg-(--area) text-on-area! font-semibold hover:opacity-88",
    button.state !== "due" && !iconOnly && "border-(--area)/38 bg-background",
    button.state === "outline" && !iconOnly && "hover:bg-(--area)/22",
    unable && "cursor-default opacity-30 focus-visible:opacity-80",
    busy && "cursor-progress",
    !large && WIDTHS[button.action],
  ]}
  data-tooltip={button.tooltip}
  aria-label={button.name}
  aria-disabled={unable || undefined}
  aria-busy={busy || undefined}
  onclick={click}
>
  <Icon
    name={ICONS[button.action]}
    class={[
      large ? "size-5" : "size-4",
      button.state !== "due" && "text-(--area)",
      (busy || button.state === "looking") && "motion-safe:animate-pulse",
    ]}
  />
  {#if !iconOnly}
    <span class={button.action === "new_batch" || large ? "" : "max-wide:hidden"}>
      {button.label}
    </span>
  {/if}
  {#if button.count}
    <span class="tabular-nums">{NUMBER.format(button.count)}</span>
  {/if}
</button>
{#if problem && element}
  <ProblemNote
    anchor={element}
    title={problem.title}
    message={problem.message}
    onDismiss={() => onDismiss?.()}
  />
{/if}
