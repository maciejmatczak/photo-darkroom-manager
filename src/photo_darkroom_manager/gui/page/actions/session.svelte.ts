// The changing flow of the window: which screen shows, the preview under way
// and the run followed, for whichever action. It decides no rule of the
// darkroom: the core refuses, the session shows what it said.

import { Refused } from "$server/api";
import type { RunGoingOnReply, RunState } from "$server/types";

import type {
  ActionKey,
  ChangingAction,
  Previewed,
  RunReply,
} from "./changing";
import { problemOf, type Problem } from "./problem-words";
import { otherRunWords } from "./run-words";

/** "home" is where the user was: the tree or one batch. */
export type View = "home" | "settings" | "preview" | "run" | "result";

/** What the session asks the server for. */
export interface SessionRequests {
  stopRun(id: string): Promise<RunState>;
  dismissRun(id: string): Promise<RunState>;
  answerClosing(answer: "keep" | "stop"): Promise<RunState>;
  readRunGoingOn(): Promise<RunGoingOnReply | null>;
}

export interface SessionEvents {
  /** A run of this window has ended: files have changed. */
  runEnded(run: RunReply): void;
  /** Another program's run, seen before, is over. */
  otherRunEnded(): void;
}

/** The preview on show, and what asked for it. */
export interface Shown {
  action: ChangingAction;
  preview: Previewed;
  /** The folder's name, to ask for the preview again. */
  name: string;
}

const CHANGED = "The files changed since the preview. This is the new one.";

export class Session {
  view = $state<View>("home");
  previewed = $state.raw<Shown>();
  /** Why the preview shown is not the one first asked for. */
  previewNote = $state("");
  starting = $state(false);
  startProblem = $state.raw<Problem>();
  run = $state.raw<RunReply | null>(null);
  closing = $state<RunState["closing"]>("no");
  /** A run of another program, as last asked. */
  other = $state.raw<RunGoingOnReply | null>(null);

  /** Where leaving a run or a result goes: the settings keep what is typed. */
  #back: "home" | "settings" = "home";
  /** Runs replaced or dismissed: a late event must not bring one back. */
  #past = new Set<string>();
  #ended = new Set<string>();
  #latestPreview = 0;

  constructor(
    readonly actions: Record<ActionKey, ChangingAction>,
    private readonly requests: SessionRequests,
    private readonly events: SessionEvents,
  ) {}

  /** The action of the run followed. */
  get action(): ChangingAction | undefined {
    return this.run ? this.actions[this.run.action] : undefined;
  }

  get running(): boolean {
    return this.run?.phase === "running";
  }

  /** Why nothing that changes files may be started now; empty: it may. */
  lockReason(now = new Date()): string {
    if (this.running) return `${this.action?.name} is running`;
    return this.other ? otherRunWords(this.other, now) : "";
  }

  /** Whether the bar at the bottom shows: on every screen but the run's. */
  get bar(): boolean {
    return !!this.run && this.view !== "run" && this.view !== "result";
  }

  /** The last preview asked for wins. A refusal reaches the caller. */
  async openPreview(action: ChangingAction, path: string, name: string) {
    const asked = ++this.#latestPreview;
    const preview = await action.preview(path, name);
    if (asked !== this.#latestPreview) return;
    this.previewed = { action, preview, name };
    this.previewNote = "";
    this.startProblem = undefined;
    this.view = "preview";
  }

  /** Show the settings; a preview still on its way is not shown any more. */
  openSettings() {
    this.#latestPreview += 1;
    this.view = "settings";
  }

  /** The settings are of another darkroom: nothing of the old one stays. */
  forget() {
    this.#latestPreview += 1;
    this.dismiss();
    this.previewed = undefined;
    this.startProblem = undefined;
    this.other = null;
    this.#back = "home";
  }

  async start(choice: string) {
    const shown = this.previewed;
    if (!shown || this.starting) return;
    this.starting = true;
    this.startProblem = undefined;
    try {
      const state = await shown.preview.start(choice);
      this.view = "run";
      this.receive(state);
      // A short run can be over before this answer, which is then old news.
      if (!this.running) this.#leaveRunScreen();
    } catch (error) {
      await this.#startFailed(shown, error);
    } finally {
      this.starting = false;
    }
  }

  async #startFailed({ action, preview, name }: Shown, error: unknown) {
    if (!(error instanceof Refused) || error.kind !== "PlanChanged") {
      this.startProblem = problemOf(error);
      if (error instanceof Refused && error.kind === "RunInProgress") {
        await this.checkOtherRun();
      }
      return;
    }
    try {
      await this.openPreview(action, preview.path, name);
      this.previewNote = CHANGED;
    } catch (again) {
      this.startProblem = problemOf(again);
    }
  }

  /** Takes in the server's state: from the events or a request's answer. */
  receive({ run, closing }: RunState) {
    const stopped = this.closing === "stopping" && closing === "no";
    this.closing = closing;
    if (!run || this.#past.has(run.id)) return;
    if (this.run && this.run.id === run.id) {
      // An event sampled before the answer that is already shown.
      if (this.run.phase !== "running" && run.phase === "running") return;
      if (run.done < this.run.done) return;
    } else if (this.run) {
      this.#past.add(this.run.id);
    }
    this.run = run;
    if (run.phase === "running") return;
    if (!this.#ended.has(run.id)) {
      this.#ended.add(run.id);
      this.events.runEnded(run);
    }
    if (this.view === "run") {
      this.#leaveRunScreen();
    } else if (stopped && this.view !== "settings") {
      // The window stayed open because something could not be done.
      this.view = "result";
    }
  }

  /** The run is over: show what was left undone, else where the user was. */
  #leaveRunScreen() {
    if (this.view !== "run") return;
    const clean = !this.run || this.action?.result(this.run).clean;
    this.view = clean ? this.#back : "result";
  }

  /** Leave the preview, run or result for where the user was. */
  leave() {
    if (this.view === "result") this.dismiss();
    this.view = this.view === "settings" ? "home" : this.#back;
    this.#back = "home";
    this.#latestPreview += 1;
  }

  /** The bar's "Show": the run while it goes on, then its result. */
  show() {
    if (!this.run) return;
    if (this.view === "settings") this.#back = "settings";
    this.view = this.running ? "run" : "result";
  }

  dismiss() {
    const run = this.run;
    if (!run || this.running) return;
    this.#past.add(run.id);
    this.run = null;
    // Forgetting it is all that is asked: a failure changes nothing here.
    this.requests.dismissRun(run.id).catch(() => {});
  }

  async stop() {
    if (!this.run || !this.running) return;
    this.receive(await this.requests.stopRun(this.run.id));
  }

  async answerClosing(answer: "keep" | "stop") {
    this.receive(await this.requests.answerClosing(answer));
  }

  /** Ask whether another program is changing files. Not polled. */
  async checkOtherRun() {
    let going: RunGoingOnReply | null;
    try {
      going = await this.requests.readRunGoingOn();
    } catch {
      return; // Not set up, or the server is gone: the screen says so.
    }
    // A run of ours is known from its events, not from the lock.
    const other = this.running ? null : going;
    const was = this.other;
    this.other = other;
    if (was && !other && !this.running) this.events.otherRunEnded();
  }
}
