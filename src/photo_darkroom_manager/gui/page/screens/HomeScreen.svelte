<!--
  Home: reads the settings' state and the darkroom, and shows the tree or one
  batch, or the settings: asked for, or first when they are not ready. A refresh keeps the old tree until the
  new one is there, and when reading fails. What the showroom and archive hold
  is asked beside it, so the darkroom never waits for them. The tree and the
  batch stay as they are, hidden, while another screen is shown. Whether
  another program is changing files is asked at reading and when the window
  gets the focus, never in a loop. After settings are saved everything is read
  again, and with another darkroom nothing of the old one is kept. The
  server's news say what else to read again.
-->
<script lang="ts">
  import { RotateCw } from "@lucide/svelte";
  import { tick, untrack } from "svelte";
  import { SvelteMap, SvelteSet } from "svelte/reactivity";

  import { createActing, type Failed } from "$actions/acting";
  import { archiving } from "$actions/archive";
  import { Jobs } from "$actions/jobs.svelte";
  import { NameDialog, type Done } from "$actions/name-dialog.svelte";
  import {
    newBatchForm,
    startingFields,
    type NewBatchFields,
  } from "$actions/new-batch";
  import { loadRename, type RenameFields } from "$actions/rename";
  import { publishing } from "$actions/publish";
  import { SettingsForm } from "$actions/settings-form.svelte";
  import { savedLine } from "$actions/settings-words";
  import { Session } from "$actions/session.svelte";
  import { tidy } from "$actions/tidy";
  import { treeNews } from "$actions/tree-news";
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
  import type {
    FolderWithActions,
    KnownDevices,
    SaveSettingsReply,
    SetupState,
  } from "$server/types";
  import { besides, foldersDownTo } from "$tree/batch-page";
  import { devicesToView, joinedWith } from "$tree/device-view";
  import { batchesOf } from "$tree/folders";
  import {
    isIn,
    knownWhereabouts,
    LOOKING,
    type Whereabouts,
  } from "$tree/whereabouts";

  let setup = $state.raw<SetupState>();
  let darkroom = $state.raw<FolderWithActions>();
  let whereabouts = $state.raw<Whereabouts>(LOOKING);
  let reading = $state(false);
  let problem = $state("");

  let known = $state.raw<KnownDevices>({ names: [], main: null });
  /** The device chosen above the tree; `undefined`: none was, yet. */
  let chosenDevice = $state<string | null>();
  const devices = $derived(
    darkroom ? devicesToView(darkroom, known.names) : [],
  );
  /** The one to show; `null`: all. One that is no longer there is not kept. */
  const device = $derived.by(() => {
    const wanted = chosenDevice === undefined ? known.main : chosenDevice;
    return wanted !== null && devices.includes(wanted) ? wanted : null;
  });

  /** Whether the tree shows the batch at *path*, filters and search aside. */
  function isInView(path: string): boolean {
    const batch = darkroom && foldersDownTo(darkroom, path).at(-1);
    return !!batch && (device === null || !!joinedWith(batch, device));
  }

  const publish = publishing((path) =>
    darkroom ? besides(darkroom, path).devices : [],
  );
  const archive = archiving((path) => {
    if (!darkroom) return [];
    const { devices, projects } = besides(darkroom, path);
    return [...devices, ...projects];
  });

  const jobs = new Jobs(api);
  const session = new Session(
    { tidy, publish, archive },
    jobs,
    api,
    {
      runEnded: (run) => {
        readTree(api.readKeptDarkroom, () => leaveIfGone(run.path));
        lookOutside();
        session.checkOtherRun();
      },
      otherRunEnded: () => read(),
    },
    sessionStorage,
  );

  const nameOf = (path: string) =>
    (darkroom && foldersDownTo(darkroom, path).at(-1)?.title) || path;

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
      readTree(api.readDarkroom);
    },
  };

  /** *batch*: the one to add devices to; none: a new batch. */
  async function openNewBatch(batch?: string) {
    const asked = ++latestNaming;
    const { names, main } = await api.readKnownDevices();
    // Another dialog or another screen was opened meanwhile.
    if (asked !== latestNaming || session.view !== "home") return;
    made = "";
    const fields = startingFields(
      // The device being looked at is the one most likely wanted.
      { names, main: device && names.includes(device) ? device : main },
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
      problem = words(error);
    }
  }

  async function openRename(path: string) {
    const asked = ++latestNaming;
    const elsewhere = (["showroom", "archive"] as const).filter((area) =>
      isIn(whereabouts, path, area),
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
    await readTree(api.readKeptDarkroom, () => {
      if (onItsPage) batchPath = path;
    });
    if (onItsPage) batchPath = path;
    lookOutside();
    made = line(nameOf(path));
    await tick();
    if (onItsPage) {
      if (left) left.path = path;
    } else if (from === null) {
      if (!isInView(path)) {
        chosenDevice = null;
        made = `${made}. All devices are shown now.`;
      }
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
        chooseFolder: api.chooseFolder,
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
      problem = words(error);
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
    news.covered();
    latestTree += 1;
    latestLook += 1;
    latestNaming += 1;
    closeNaming();
    session.forget();
    failures.clear();
    started.clear();
    darkroom = undefined;
    whereabouts = LOOKING;
    batchPath = null;
    chosenDevice = undefined;
    left = undefined;
    away = undefined;
    problem = "";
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
    // The buttons and the other areas may have changed with the same darkroom.
    whereabouts = LOOKING;
    await read(true);
  }

  let latestLook = 0;
  let looking: AbortController | undefined;

  async function lookOutside() {
    const look = ++latestLook;
    // Waiting for an answer nobody wants would hold up the next requests.
    looking?.abort();
    looking = new AbortController();
    let found: Whereabouts;
    try {
      found = knownWhereabouts(await api.readWhereabouts(looking.signal));
    } catch (error) {
      found = { state: "failed", reason: words(error) };
    }
    // A slow answer must not replace a newer one.
    if (look === latestLook) whereabouts = found;
  }

  let latestTree = 0;

  /**
   * Takes in a tree; a slow answer must not replace a newer one. *then* runs
   * before the new tree is drawn.
   */
  async function readTree(
    request: () => Promise<FolderWithActions>,
    then: () => void = () => {},
  ) {
    news.covered();
    const asked = ++latestTree;
    try {
      const found = await request();
      if (asked === latestTree) {
        darkroom = found;
        then();
      }
      problem = "";
    } catch (error) {
      problem = words(error);
    }
  }

  const news = treeNews(() => {
    if (!darkroom) return;
    readTree(api.readKeptDarkroom);
    lookOutside();
  });

  let latestRead = 0;

  /**
   * *anew*: after a save or news, even while an older reading goes on.
   * *tree*: how to read the darkroom; `null`: it is not read.
   */
  async function read(
    anew = false,
    tree: (() => Promise<FolderWithActions>) | null = api.readDarkroom,
  ) {
    if (reading && !anew) return;
    const mine = ++latestRead;
    reading = true;
    try {
      const state = await api.readSetup();
      if (mine !== latestRead) return;
      if (state.ready) {
        lookOutside();
        session.checkOtherRun();
        if (tree) news.covered();
        const asked = tree ? ++latestTree : latestTree;
        const [found, named] = await Promise.all([
          tree?.(),
          api.readKnownDevices(),
        ]);
        if (mine === latestRead) known = named;
        if (found && asked === latestTree) darkroom = found;
      } else if (darkroom) {
        const reasons = Object.entries(state.problems).map((p) => p.join(": "));
        throw new Error(reasons.join("; ") || "The app is not set up.");
      }
      if (mine !== latestRead) return;
      const firstScreen = setup && !setup.ready;
      setup = state;
      problem = "";
      // Set up elsewhere meanwhile: the first screen has done its part. Only
      // that one: settings asked for during a refresh are still to open.
      if (state.ready && firstScreen) closeSettings();
      // The first screen: there is nothing to show before it is filled in.
      if (!state.ready && !darkroom && !settings) await loadSettings();
    } catch (error) {
      if (mine === latestRead) problem = words(error);
    } finally {
      if (mine === latestRead) reading = false;
    }
  }
  read();

  /**
   * The settings changed, or news was missed: read what is shown again. What
   * is typed at the first set up is not thrown away for it.
   */
  function readShown(tree: (() => Promise<FolderWithActions>) | null) {
    if (setup && !setup.ready && settings?.changed) return;
    read(true, tree);
    // An open settings screen with nothing typed shows what is stored now.
    if (settings && !settings.changed && !settings.saving) {
      loadSettings().catch((error) => (problem = words(error)));
    }
  }

  $effect(() =>
    api.followEvents({
      job: (job) => jobs.receive(job),
      darkroom: news.changed,
      // A darkroom on show is told of by the news of its own.
      settings: () => readShown(darkroom ? null : api.readKeptDarkroom),
      closing: (closing) => session.closingIs(closing),
      connected: (again) => {
        session.reconnected();
        jobs.connected();
        if (again) readShown(api.readKeptDarkroom);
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

  let batchPath = $state<string | null>(null);
  /** The batch's page shows all devices, though the tree shows one. */
  let wholeBatch = $state(false);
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
    const isThere = wholeBatch
      ? foldersDownTo(darkroom, batchPath).length > 0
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
        {devices}
        {device}
        onDevice={(next) => (chosenDevice = next)}
        {reading}
        {problem}
        {whereabouts}
        {acting}
        {lock}
        onRefresh={() => read()}
        onOpenBatch={openBatch}
        onNewBatch={askForNewBatch}
        onSettings={openSettings}
      />
    </div>
    {#if batchPath !== null}
      <BatchScreen
        {darkroom}
        path={batchPath}
        {device}
        bind:whole={wholeBatch}
        {reading}
        {problem}
        {whereabouts}
        {acting}
        {lock}
        active={session.view === "home" && !naming}
        onRefresh={() => read()}
        onBack={backToTree}
        onSettings={openSettings}
      />
    {/if}
  </div>
{:else if setup && !setup.ready && settings && session.view === "home"}
  <AppBar actions={[]} />
  <SettingsScreen form={settings} {lock} />
{:else if session.view === "home"}
  <AppBar actions={[]} />
  {#if reading}
    <Notice>Reading the darkroom…</Notice>
  {:else}
    <Notice title="The darkroom could not be read" problem>
      <p>{problem}</p>
      <Button variant="outline" onclick={() => read()}>
        <RotateCw />Try again
      </Button>
    </Notice>
  {/if}
{/if}
{#if settings && session.view === "settings"}
  <AppBar actions={[]} />
  <SettingsScreen form={settings} {lock} onBack={closeSettings} />
{/if}
<!-- As a list, so that a dialog going away never reads the one after it. -->
{#each naming ? [naming] : [] as shown (shown)}
  {#if shown.of === "rename"}
    <RenameDialog model={shown.model} {lock} onClose={closeNaming} />
  {:else}
    <NewBatchDialog
      model={shown.model}
      devices={shown.devices}
      batches={darkroom ? batchesOf(darkroom) : []}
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
