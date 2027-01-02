<!--
  Home: asks how the app is set up and shows the tree or one batch, or the
  settings: asked for, or first when they are not ready. The darkroom is what
  the server knows of it, for the device chosen (`shown-darkroom`): the
  server's news say when to take it again, and Refresh has everything, or the one batch on show, read
  again. The tree and the batch stay as they are, hidden, while another screen
  is shown. Whether another program is changing files is asked at reading and
  when the window gets the focus, never in a loop. After settings are saved
  everything is read again, and with another darkroom nothing of the old one is
  kept.
-->
<script lang="ts">
  import { RotateCw } from "@lucide/svelte";
  import { tick, untrack } from "svelte";
  import { SvelteMap, SvelteSet } from "svelte/reactivity";

  import { createActing, type Failed } from "$actions/acting";
  import { archive } from "$actions/archive";
  import { Jobs } from "$actions/jobs.svelte";
  import { NameDialog, type Done } from "$actions/name-dialog.svelte";
  import {
    newBatchForm,
    startingFields,
    type NewBatchFields,
  } from "$actions/new-batch";
  import { loadRename, type RenameFields } from "$actions/rename";
  import { publish } from "$actions/publish";
  import { SettingsForm } from "$actions/settings-form.svelte";
  import { savedLine } from "$actions/settings-words";
  import { Session } from "$actions/session.svelte";
  import { ShownDarkroom } from "$actions/shown-darkroom.svelte";
  import { tidy } from "$actions/tidy";
  import { AppBar } from "$blocks/app-bar";
  import { Button } from "$blocks/button";
  import { Notice } from "$blocks/notice";
  import BatchScreen from "$screens/BatchScreen.svelte";
  import NewBatchDialog from "$screens/NewBatchDialog.svelte";
  import RenameDialog from "$screens/RenameDialog.svelte";
  import Runs from "$screens/Runs.svelte";
  import SettingsScreen from "$screens/SettingsScreen.svelte";
  import TreeScreen from "$screens/TreeScreen.svelte";
  import * as api from "$server/api";
  import type { SaveSettingsReply, SetupState } from "$server/types";
  import { joinWindow } from "$server/window";
  import { batchAt, batchEntry, folderAt } from "$tree/batch-page";
  import { batchesOf, type BatchToChoose } from "$tree/folders";
  import { isIn } from "$tree/showroom-and-archive";

  let setup = $state.raw<SetupState>();
  const shown = new ShownDarkroom(api, { waitsForDevice: true });
  const darkroom = $derived(shown.tree);
  /** How the app is set up is being asked, and what goes with it. */
  let asking = $state(false);
  const reading = $derived(asking || shown.reading);

  let batchPath = $state<string | null>(null);
  /** The batch's page shows all devices, though the tree shows one. */
  let wholeBatch = $state(false);
  /** The batch of the page as the tree has it, and of all devices. */
  const entry = $derived(
    darkroom && batchPath !== null
      ? batchEntry(darkroom, batchPath)
      : undefined,
  );
  const ofAll = $derived(
    shown.batch?.path === batchPath ? shown.batch?.folder : undefined,
  );
  $effect(() => {
    // Only when the page needs more than the tree has: to show all devices.
    const path =
      shown.device !== null && (wholeBatch || !entry) ? batchPath : null;
    untrack(() => shown.watch(path));
  });

  /** Whether the tree shows the batch at *path*, filters and search aside. */
  const isInView = (path: string): boolean =>
    !!darkroom && !!batchEntry(darkroom, path);

  const jobs = new Jobs(api);
  /** A window shows the page, not a plain browser. */
  let inWindow = $state(false);
  const appWindow = joinWindow({
    there: () => (inWindow = true),
    closing: (closing) => session.closingIs(closing),
  });
  $effect(() => appWindow.leave);
  const session = new Session(
    { tidy, publish, archive },
    jobs,
    {
      answerClosing: appWindow.answerClosing,
      readRunGoingOn: api.readRunGoingOn,
    },
    {
      runEnded: (run) => {
        shown.take(() => leaveIfGone(run.path));
        session.checkOtherRun();
      },
      otherRunEnded: () => read({ fresh: "" }),
    },
    sessionStorage,
  );

  const nameOf = (path: string) =>
    (ofAll?.path === path ? ofAll : darkroom && folderAt(darkroom, path))
      ?.title || path;

  const failures = new SvelteMap<string, Failed>();
  const started = new SvelteSet<string>();

  const acting = createActing(
    {
      tidy: (path) => session.openPreview(tidy, path, nameOf(path)),
      publish: (path) => session.openPreview(publish, path, nameOf(path)),
      archive: (path) => session.openPreview(archive, path, nameOf(path)),
      rename: openRename,
      new_batch: () => openNewBatch(),
      add_device: (path) => openNewBatch(path),
      open: api.openFolder,
      cull: api.cullFolder,
      edit: api.editFolder,
      open_album: api.openAlbum,
      open_archive: api.openArchiveFolder,
    },
    failures,
    started,
  );

  /** With one device shown: every batch, for the dialog to add devices to. */
  let allBatches = $state.raw<BatchToChoose[]>();

  async function readAllBatches() {
    const { tree } = await api.readTree({ depth: 3 });
    if (tree) allBatches = batchesOf(tree);
  }

  // The darkroom changed while the dialog shows: so may have its batches.
  $effect(() => {
    darkroom;
    untrack(() => {
      if (naming?.of !== "new batch" || !allBatches) return;
      readAllBatches().catch((error) => (shown.problem = words(error)));
    });
  });

  /** The dialog on show, if one is; the known devices, for a new batch. */
  let naming = $state.raw<
    | { of: "new batch"; model: NameDialog<NewBatchFields>; devices: string[] }
    | { of: "rename"; model: NameDialog<RenameFields> }
  >();
  let latestNaming = 0;
  /** What was just made or renamed, for the line at the bottom. */
  let made = $state("");
  let tree = $state<TreeScreen>();

  const namingEvents = {
    done: (done: Done) => batchNamed(done),
    // The tree is out of date, or another program is at work.
    changedOutside: () => {
      session.checkOtherRun();
      shown.refresh();
    },
  };

  /** *batch*: the one to add devices to; none: a new batch. */
  async function openNewBatch(batch?: string) {
    const asked = ++latestNaming;
    allBatches = undefined;
    const [{ names, main }] = await Promise.all([
      api.readDevices(),
      shown.device === null ? undefined : readAllBatches(),
    ]);
    // Another dialog or another screen was opened meanwhile.
    if (asked !== latestNaming || session.view !== "home") return;
    made = "";
    const looking = shown.wanted;
    const fields = startingFields(
      // The device being looked at is the one most likely wanted.
      { names, main: looking && names.includes(looking) ? looking : main },
      batch,
    );
    naming = {
      of: "new batch",
      model: new NameDialog(newBatchForm(jobs), fields, namingEvents),
      devices: names,
    };
  }

  /** From the top bar, which has no place of its own for what goes wrong. */
  async function askForNewBatch() {
    try {
      await openNewBatch();
    } catch (error) {
      shown.problem = words(error);
    }
  }

  async function openRename(path: string) {
    const asked = ++latestNaming;
    const batch = darkroom && batchAt(darkroom, path, ofAll ?? undefined);
    const elsewhere = (["showroom", "archive"] as const).filter(
      (area) => batch && isIn(batch, area),
    );
    const { form, fields } = await loadRename(path, jobs, elsewhere);
    // Another dialog or another screen was opened meanwhile.
    if (asked !== latestNaming || session.view !== "home") return;
    made = "";
    naming = {
      of: "rename",
      model: new NameDialog(form, fields, namingEvents),
    };
  }

  function closeNaming() {
    naming?.model.close();
    naming = undefined;
  }

  /** A batch was created, renamed or got a device: show it, and say so. */
  async function batchNamed({ path, from, line }: Done) {
    closeNaming();
    // One bar: an ended run's makes way.
    session.dismiss();
    session.notice = "";
    const onItsPage = from !== null && batchPath === from;
    if (from) tree?.moved(from, path);
    if (onItsPage) shown.renamed(from, path);
    await shown.take(() => {
      if (onItsPage) batchPath = path;
    });
    if (onItsPage) batchPath = path;
    // A new batch without the device on show: all of them, before the line
    // names it from the tree.
    const switched = from === null && !isInView(path);
    if (switched) await shown.choose(null);
    made = line(nameOf(path));
    if (switched) made = `${made}. All devices are shown now.`;
    await tick();
    if (onItsPage) {
      if (left) left.path = path;
    } else if (from === null) {
      await openBatch(path);
    } else {
      await showInTree(path);
    }
  }

  async function showInTree(path: string) {
    if (await tree?.reveal(path)) {
      made = `${made}. The filter was cleared to show it.`;
    }
  }

  const words = (error: unknown) =>
    error instanceof Error ? error.message : String(error);

  /** The settings screen's form, while it shows. */
  let settings = $state.raw<SettingsForm>();
  let latestSettings = 0;

  /** Read the stored settings into a new form. False: no longer wanted. */
  async function loadSettings(): Promise<boolean> {
    const asked = ++latestSettings;
    const reply = await api.readSettings();
    // Typed while it was being read: that stays.
    if (asked !== latestSettings || settings?.changed) return false;
    settings?.close();
    settings = new SettingsForm(
      reply,
      {
        check: api.checkSettings,
        look: api.lookAtArea,
        save: api.saveSettings,
        chooseFolder: appWindow.chooseFolder,
      },
      {
        saved: settingsSaved,
        runFound: () => session.checkOtherRun(),
      },
    );
    return true;
  }

  async function openSettings() {
    closeNaming();
    made = "";
    try {
      if (!(await loadSettings())) return;
    } catch (error) {
      shown.problem = words(error);
      return;
    }
    session.openSettings();
    session.checkOtherRun();
  }

  function closeSettings() {
    latestSettings += 1;
    settings?.close();
    settings = undefined;
    if (session.view === "settings") session.leave();
  }

  /** Nothing of the old darkroom stays: not a folder open, not a result. */
  function forgetDarkroom() {
    shown.forget();
    latestNaming += 1;
    closeNaming();
    session.forget();
    failures.clear();
    started.clear();
    batchPath = null;
    allBatches = undefined;
    left = undefined;
    away = undefined;
  }

  async function settingsSaved(
    reply: SaveSettingsReply,
    warnings: Record<string, string>,
  ) {
    closeSettings();
    // One bar: an ended run's makes way.
    session.dismiss();
    if (reply.darkroom_changed) {
      forgetDarkroom();
      setup = undefined;
    }
    made = savedLine(warnings, reply.kept_copy);
    await read({ anew: true, fresh: "" });
  }

  let latestRead = 0;

  /**
   * Ask how the app is set up, and take the darkroom: with *fresh*, once the
   * folder at it ("": everything) is read again. *anew*: also while an older
   * call goes on.
   */
  async function read({ anew = false, fresh = undefined as string | undefined } = {}) {
    if (asking && !anew) return;
    const mine = ++latestRead;
    asking = true;
    try {
      const { setup: state } = await api.readSettings();
      if (mine !== latestRead) return;
      if (state.ready) {
        session.checkOtherRun();
        const named = api.readDevices().then(({ main }) => {
          if (mine === latestRead) shown.startWith(main);
        });
        // The tree is asked for the main device: that one first.
        if (!shown.started) await named;
        await Promise.all([
          named,
          fresh === undefined ? shown.take() : shown.refresh(fresh),
        ]);
      } else if (darkroom) {
        const reasons = Object.entries(state.problems).map((p) => p.join(": "));
        throw new Error(reasons.join("; ") || "The app is not set up.");
      }
      if (mine !== latestRead) return;
      const firstScreen = setup && !setup.ready;
      setup = state;
      // Set up elsewhere meanwhile: the first screen has done its part. Only
      // that one: settings asked for during a refresh are still to open.
      if (state.ready && firstScreen) closeSettings();
      // The first screen: there is nothing to show before it is filled in.
      if (!state.ready && !darkroom && !settings) await loadSettings();
    } catch (error) {
      if (mine === latestRead) shown.problem = words(error);
    } finally {
      if (mine === latestRead) asking = false;
    }
  }
  read();

  /**
   * The settings changed, or news was missed: read what is shown again. What
   * is typed at the first set up is not thrown away for it.
   */
  function readShown() {
    if (setup && !setup.ready && settings?.changed) return;
    read({ anew: true });
    // An open settings screen with nothing typed shows what is stored now.
    if (settings && !settings.changed && !settings.saving) {
      loadSettings().catch((error) => (shown.problem = words(error)));
    }
  }

  /** There is no darkroom to ask for while the app is not set up. */
  const isSetUp = () => setup?.ready !== false;

  $effect(() =>
    api.followEvents({
      job: (job) => jobs.receive(job),
      darkroom: () => isSetUp() && shown.changed(),
      settings: () => readShown(),
      connected: (again) => {
        jobs.connected();
        if (again) {
          shown.reconnected();
          readShown();
        } else if (isSetUp()) {
          // A reading may have ended before the news began.
          shown.take();
        }
      },
    }),
  );

  const lock = $derived(session.lockReason());

  // Another screen hides the tree or the batch; coming back finds them as
  // they were left: as far down, and on the button that was used.
  let away: { scroll: number; focused: Element | null } | undefined;

  $effect.pre(() => {
    const view = session.view;
    untrack(() => {
      if (view !== "home") {
        away ??= { scroll: scrollY, focused: document.activeElement };
        // Something else is being done: the last line is old news.
        made = "";
      }
    });
  });

  $effect(() => {
    const view = session.view;
    untrack(() => {
      if (view !== "home") {
        scrollTo(0, 0);
      } else if (away) {
        const { scroll, focused } = away;
        away = undefined;
        scrollTo(0, scroll);
        if (focused instanceof HTMLElement && focused.isConnected) {
          focused.focus({ preventScroll: true });
        }
      }
    });
  });

  // Where the tree was when a batch was opened: how far down, and where the
  // clicked name stood; a batch opened without a click has no name to go to.
  let left:
    | { scroll: number; path: string; name?: HTMLElement; top: number }
    | undefined;

  async function openBatch(path: string, name?: HTMLElement) {
    left = {
      scroll: scrollY,
      path,
      name,
      top: name?.getBoundingClientRect().top ?? 0,
    };
    wholeBatch = false;
    batchPath = path;
    await tick();
    scrollTo(0, 0);
  }

  /**
   * A run of this window took what the batch's page shows out of the darkroom,
   * the batch or its one device on show: back to the tree, as it was left. The
   * page must not turn into the other devices' under the user's hand.
   */
  function leaveIfGone(path: string) {
    if (batchPath === null || !darkroom) return;
    const ofThisBatch = path === batchPath || path.startsWith(`${batchPath}/`);
    const isThere =
      wholeBatch && shown.device !== null
        ? ofAll !== null
        : isInView(batchPath);
    if (ofThisBatch && !isThere) {
      backToTree();
    }
  }

  async function backToTree() {
    if (batchPath === null) return;
    batchPath = null;
    await tick();
    if (!left) return;
    const { scroll, path, name, top } = left;
    scrollTo(0, scroll);
    if (!name?.isConnected) {
      // New or renamed since: its row is found by its path.
      if (isInView(path)) {
        await showInTree(path);
        return;
      }
      // The batch is gone, or hidden now: the keyboard goes on from the line that says so.
      document
        .querySelector<HTMLElement>('section[aria-label="Run"] button')
        ?.focus({ preventScroll: true });
      return;
    }
    name.focus({ preventScroll: true });
    // Rows that were not laid out may have had their height guessed.
    requestAnimationFrame(() => {
      scrollBy(0, name.getBoundingClientRect().top - top);
    });
  }
</script>

<svelte:window onfocus={() => setup?.ready && session.checkOtherRun()} />

{#if darkroom}
  <div hidden={session.view !== "home"}>
    <div hidden={batchPath !== null}>
      <TreeScreen
        bind:this={tree}
        {darkroom}
        devices={shown.devices}
        device={shown.device}
        switchingTo={shown.switchingTo}
        found={shown.found}
        hidden={shown.hidden}
        onDevice={(next) => shown.choose(next)}
        {reading}
        problem={shown.problem}
        {acting}
        {lock}
        onRefresh={() => read({ fresh: "" })}
        onOpenBatch={openBatch}
        onNewBatch={askForNewBatch}
        onSettings={openSettings}
      />
    </div>
    {#if batchPath !== null}
      <BatchScreen
        {entry}
        all={ofAll}
        path={batchPath}
        device={shown.device}
        bind:whole={wholeBatch}
        {reading}
        problem={shown.problem}
        {acting}
        {lock}
        active={session.view === "home" && !naming}
        onRefresh={() => read({ fresh: batchPath ?? "" })}
        onBack={backToTree}
        onSettings={openSettings}
      />
    {/if}
  </div>
{:else if setup && !setup.ready && settings && session.view === "home"}
  <AppBar actions={[]} />
  <SettingsScreen form={settings} {lock} canChooseFolder={inWindow} />
{:else if session.view === "home"}
  <AppBar actions={[]} />
  {#if reading}
    <Notice>Reading the darkroom…</Notice>
  {:else}
    <Notice title="The darkroom could not be read" problem>
      <p>{shown.problem}</p>
      <Button variant="outline" onclick={() => read({ fresh: "" })}>
        <RotateCw />Try again
      </Button>
    </Notice>
  {/if}
{/if}
{#if settings && session.view === "settings"}
  <AppBar actions={[]} />
  <SettingsScreen
    form={settings}
    {lock}
    canChooseFolder={inWindow}
    onBack={closeSettings}
  />
{/if}
<!-- As a list, so that a dialog going away never reads the one after it. -->
{#each naming ? [naming] : [] as shown (shown)}
  {#if shown.of === "rename"}
    <RenameDialog model={shown.model} {lock} onClose={closeNaming} />
  {:else}
    <NewBatchDialog
      model={shown.model}
      devices={shown.devices}
      batches={allBatches ?? (darkroom ? batchesOf(darkroom) : [])}
      {lock}
      onClose={closeNaming}
    />
  {/if}
{/each}
<Runs
  {session}
  {acting}
  {made}
  onCloseMade={() => (made = "")}
  onCheckAgain={() => read()}
  backLabel={batchPath === null ? "Back to the darkroom" : "Back to the batch"}
/>
