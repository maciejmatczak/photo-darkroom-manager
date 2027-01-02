// The changing flow of the window: which screen shows, the preview under way
// and what is said about the run, for whichever action. It follows the jobs
// (jobs.svelte.ts) and remembers what of them the user put away. It decides no
// rule of the darkroom: the core refuses, the session shows what it said.

import { Refused } from "$server/api";
import type { JobReply, RunGoingOnReply } from "$server/types";
import type { Closing, ClosingAnswer } from "$server/window";

import {
  isRun,
  type ActionKey,
  type ChangingAction,
  type Previewed,
  type Run,
} from "./changing";
import type { Jobs } from "./jobs.svelte";
import { problemOf, type Problem } from "./problem-words";
import { otherRunWords } from "./run-words";

/** "home" is where the user was: the tree or one batch. */
export type View = "home" | "settings" | "preview" | "run" | "result";

/** What the session asks for besides the jobs: of the window and the server. */
export interface SessionRequests {
  /** What comes of it is told to `closingIs`. */
  answerClosing(answer: ClosingAnswer): Promise<void>;
  readRunGoingOn(): Promise<RunGoingOnReply | null>;
}

export interface SessionEvents {
  /** A run has ended that may have changed files. */
  runEnded(run: Run): void;
  /** Another program's run, seen before, is over. */
  otherRunEnded(): void;
}

/** Where what is put away is kept; `sessionStorage` has this shape. */
export interface Memory {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
}

/** The preview on show, and what asked for it. */
export interface Shown {
  action: ChangingAction;
  preview: Previewed;
  /** The folder's name, to ask for the preview again. */
  name: string;
}

const CHANGED = "The files changed since the preview. This is the new one.";

/** Longer checking than this is shown on the run's screen. */
export const SLOW_CHECK_MS = 500;

const DISMISSED = "darkroom.dismissed";
const REMEMBERED = 20;

/** Under way: what a job other than a run is doing, for the lock's reason. */
const ONE_STEP = {
  rename: "A batch is being renamed",
  new_batch: "A batch is being created",
  add_devices: "Devices are being added",
};

/** Ended with nothing changed and nothing to report: refused, or stopped. */
const cameToNothing = (job: Run) =>
  job.phase === "ended" && !job.report && job.outcome !== "failed";

/** The line about a run that was refused or stopped before it began. */
function nothingChanged(action: string, { name, outcome, error }: Run) {
  const what = `${action} of ${name}`;
  if (outcome === "stopped") return `${what} stopped. Nothing was changed.`;
  const why =
    error?.kind === "PlanChanged"
      ? "the files changed since the preview"
      : error?.message;
  return `${what} did not start: ${why}. Nothing was changed.`;
}

export class Session {
  view = $state<View>("home");
  previewed = $state.raw<Shown>();
  /** Why the preview shown is not the one first asked for. */
  previewNote = $state("");
  /** The answer to clashes last started with, for the preview on show. */
  choice = $state<string>();
  /** The preview shown asked for its job, which is not yet under way. */
  starting = $state(false);
  startProblem = $state.raw<Problem>();
  closing = $state<Closing>("no");
  /** A run of another program, as last asked. */
  other = $state.raw<RunGoingOnReply | null>(null);
  /** The line about a run that came to nothing. */
  notice = $state("");
  /** Whether it is about something that went wrong, not a stop asked for. */
  noticeIsTrouble = $state(false);

  /** Where leaving a run or a result goes: the settings keep what is typed. */
  #back: "home" | "settings" = "home";
  #dismissed = $state.raw<readonly string[]>([]);
  /** The run the window stayed open for, until its end has been heard of. */
  #stayedOpen: string | undefined;
  /** The run whose result has its screen. */
  #resultOf = $state<string>();
  /** The job the preview asked for, until it has ended. */
  #asked: { id: string; shown: Shown } | undefined;
  #slow: ReturnType<typeof setTimeout> | undefined;
  #ended = new Set<string>();
  #latestPreview = 0;

  constructor(
    readonly actions: Record<ActionKey, ChangingAction>,
    private readonly jobs: Jobs,
    private readonly requests: SessionRequests,
    private readonly events: SessionEvents,
    private readonly memory: Memory,
  ) {
    try {
      this.#dismissed = JSON.parse(memory.getItem(DISMISSED) ?? "[]");
    } catch {
      // Nothing readable is kept: nothing was put away.
    }
    jobs.subscribe((job) => this.#jobChanged(job));
  }

  /**
   * The run there is something to say about: the latest one under way, or
   * with a result, unless that was put away.
   */
  get run(): Run | null {
    const runs = this.jobs.all.filter(
      (job): job is Run => isRun(job) && !cameToNothing(job),
    );
    // The one under way goes first: another's end can be heard of after it.
    const latest = runs.findLast((job) => job.phase !== "ended") ?? runs.at(-1);
    return latest && !this.#dismissed.includes(latest.id) ? latest : null;
  }

  /** The run on the result screen, also once a newer one has begun. */
  get resultRun(): Run | null {
    const job = this.jobs.all.find((job) => job.id === this.#resultOf);
    return job && isRun(job) ? job : null;
  }

  /** The action of the run. */
  get action(): ChangingAction | undefined {
    const run = this.run;
    return run ? this.actions[run.kind] : undefined;
  }

  get running(): boolean {
    const run = this.run;
    return !!run && run.phase !== "ended";
  }

  /** Why nothing that changes files may be started now; empty: it may. */
  lockReason(now = new Date()): string {
    const job = this.#underWay();
    if (job) {
      return isRun(job)
        ? `${this.actions[job.kind].name} is running`
        : ONE_STEP[job.kind];
    }
    return this.other ? otherRunWords(this.other, now) : "";
  }

  /** Whether the bar at the bottom shows: on every screen but the run's. */
  get bar(): boolean {
    // The preview's own button says that its job is being started.
    const onItsButton =
      this.starting && this.view === "preview" && this.running;
    return (
      !!this.run &&
      this.view !== "run" &&
      this.view !== "result" &&
      !onItsButton
    );
  }

  /** The last preview asked for wins. A refusal reaches the caller. */
  async openPreview(action: ChangingAction, path: string, name: string) {
    const asked = ++this.#latestPreview;
    const preview = await action.preview(path, name);
    if (asked !== this.#latestPreview) return;
    this.previewed = { action, preview, name };
    this.previewNote = "";
    this.choice = undefined;
    this.starting = false;
    this.startProblem = undefined;
    this.notice = "";
    this.view = "preview";
  }

  /** Show the settings; a preview still on its way is not shown any more. */
  openSettings() {
    this.#latestPreview += 1;
    this.starting = false;
    this.notice = "";
    this.view = "settings";
  }

  /** The settings are of another darkroom: nothing of the old one stays. */
  forget() {
    this.#latestPreview += 1;
    this.dismiss();
    this.previewed = undefined;
    this.starting = false;
    this.startProblem = undefined;
    this.notice = "";
    this.other = null;
    this.#asked = undefined;
    this.#back = "home";
  }

  async start(choice: string) {
    const shown = this.previewed;
    if (!shown || this.starting) return;
    this.starting = true;
    this.startProblem = undefined;
    this.notice = "";
    this.choice = choice;
    try {
      const job = await this.jobs.start(shown.preview.start(choice));
      if (!isRun(job)) return;
      this.#asked = { id: job.id, shown };
      clearTimeout(this.#slow);
      this.#slow = setTimeout(() => this.#checkingIsSlow(), SLOW_CHECK_MS);
      // Its news may have come before this answer.
      this.#followAsked(job);
    } catch (error) {
      if (this.previewed !== shown) return;
      this.starting = false;
      await this.#sayRefused(error);
    }
  }

  async #sayRefused(error: unknown) {
    this.startProblem = problemOf(error);
    if (error instanceof Refused && error.kind === "RunInProgress") {
      await this.checkOtherRun();
    }
  }

  #checkingIsSlow() {
    const asked = this.#asked;
    const job = asked && this.jobs.get(asked.id);
    if (job?.phase === "checking" && this.#onItsPreview(asked!.shown)) {
      this.view = "run";
      this.starting = false;
    }
  }

  #onItsPreview(shown: Shown) {
    return this.view === "preview" && this.previewed === shown;
  }

  #underWay(): JobReply | undefined {
    return this.jobs.all.findLast((job) => job.phase !== "ended");
  }

  #jobChanged(job: JobReply) {
    // A job of ours was not another program's.
    if (this.other && job.phase === "ended") this.checkOtherRun();
    if (!isRun(job)) return;
    const justEnded = job.phase === "ended" && !this.#ended.has(job.id);
    if (justEnded) {
      this.#ended.add(job.id);
      if (!cameToNothing(job)) this.events.runEnded(job);
    }
    this.#showStayedOpen();
    if (job.id === this.#asked?.id) this.#followAsked(job);
    else if (justEnded && this.view === "run" && !this.running) {
      this.#leaveRunScreen(job);
    }
  }

  /** What becomes of the preview that asked for *job*. */
  #followAsked(job: Run) {
    const asked = this.#asked;
    if (!asked || job.id !== asked.id || job.phase === "checking") return;
    const onPreview = this.#onItsPreview(asked.shown);
    if (job.phase === "working") {
      if (onPreview) this.view = "run";
      this.starting = false;
      return;
    }
    clearTimeout(this.#slow);
    this.#asked = undefined;
    const here = onPreview || this.view === "run";
    if (job.outcome === "refused" && here) {
      this.view = "preview";
      this.#refused(job, asked.shown);
      return;
    }
    if (this.previewed === asked.shown) this.starting = false;
    // A run over before its screen showed is treated as one that did.
    if (here) this.view = "run";
    if (cameToNothing(job) || this.view === "run") this.#leaveRunScreen(job);
  }

  /** The job of the preview on show was refused: say why, there. */
  async #refused(job: Run, { action, preview, name }: Shown) {
    const error = new Refused(job.error!);
    if (error.kind !== "PlanChanged") {
      this.starting = false;
      await this.#sayRefused(error);
      return;
    }
    // Its button stays busy until the new preview is there.
    this.starting = true;
    try {
      await this.openPreview(action, preview.path, name);
      this.previewNote = CHANGED;
    } catch (again) {
      this.startProblem = problemOf(again);
      this.starting = false;
    }
  }

  /** The run is over: show what was left undone, else where the user was. */
  #leaveRunScreen(job: Run) {
    const onScreen = this.view === "run";
    if (cameToNothing(job)) {
      if (onScreen) this.view = this.#back;
      this.notice = nothingChanged(this.actions[job.kind].name, job);
      this.noticeIsTrouble = job.outcome !== "stopped";
    } else if (onScreen) {
      const clean = this.actions[job.kind].result(job).clean;
      if (clean) this.view = this.#back;
      else this.#showResult(job);
    }
  }

  #showResult(job: Run) {
    this.#resultOf = job.id;
    this.view = "result";
  }

  /** Leave the preview, run or result for where the user was. */
  leave() {
    if (this.view === "result") this.#putAway(this.resultRun);
    if (this.view === "preview") this.starting = false;
    this.view = this.view === "settings" ? "home" : this.#back;
    this.#back = "home";
    this.#latestPreview += 1;
  }

  /** The bar's "Show": the run while it goes on, then its result. */
  show() {
    const run = this.run;
    if (!run) return;
    if (this.view === "settings") this.#back = "settings";
    this.notice = "";
    if (this.running) this.view = "run";
    else this.#showResult(run);
  }

  dismiss() {
    this.#putAway(this.run);
  }

  #putAway(run: Run | null) {
    if (!run || run.phase !== "ended") return;
    this.#dismissed = [...this.#dismissed, run.id].slice(-REMEMBERED);
    this.memory.setItem(DISMISSED, JSON.stringify(this.#dismissed));
  }

  async stop() {
    const run = this.run;
    if (run && this.running) await this.jobs.stop(run.id);
  }

  /** The window's word on the question about closing it. */
  closingIs(closing: Closing) {
    const stopped = this.closing === "stopping" && closing === "no";
    this.closing = closing;
    // The window stayed open because something could not be done.
    if (stopped) {
      this.#stayedOpen = this.run?.id;
      this.#showStayedOpen();
    }
  }

  /** The window may say so before the run's end is heard of. */
  #showStayedOpen() {
    const job = this.#stayedOpen && this.jobs.get(this.#stayedOpen);
    if (!job || !isRun(job) || job.phase !== "ended") return;
    this.#stayedOpen = undefined;
    if (this.view !== "settings") this.#showResult(job);
  }

  async answerClosing(answer: ClosingAnswer) {
    await this.requests.answerClosing(answer);
  }

  /** Ask whether another program is changing files. Not polled. */
  async checkOtherRun() {
    let going: RunGoingOnReply | null;
    try {
      going = await this.requests.readRunGoingOn();
    } catch {
      return; // Not set up, or the server is gone: the screen says so.
    }
    // A job of ours is known from its news, not from the lock.
    const other = this.#underWay() ? null : going;
    const was = this.other;
    this.other = other;
    if (was && !other && !this.#underWay()) this.events.otherRunEnded();
  }
}
