// A dialog that names a batch: new batch and rename. It asks the server what
// the fields as they are would do, and does it when told. The last question
// wins: an answer to older fields is dropped, and a press acts on the fields
// as they are, never on an older answer. It knows no rule of names: the core
// says which part is wrong.

import { Refused } from "$server/api";

import { problemOf, sentence } from "./problem-words";

export type Field = "device" | "date" | "title";

/** What every such dialog has; what it holds of devices is its form's. */
export interface Fields {
  date: string;
  title: string;
}

/** Where a reason is shown: at a field, at the path, or for the whole dialog. */
export type Place = Field | "path" | null;

export interface Reason {
  at: Place;
  message: string;
}

/** What the fields as they are would do. */
export interface Answer {
  /** The paths, each with a word for what it is. */
  paths: { label: string; path: string }[];
  /** To be read before it is done, like a new device. */
  note: string | null;
  /** Why the button does nothing. */
  idle: string | null;
  /** The dialog's title and button for just these fields, if not the form's. */
  title?: string;
  button?: string;
  /** The batch that is there already, and would get what is asked. */
  addsTo?: string;
  run(): Promise<Done>;
}

export interface Done {
  /** The batch now. */
  path: string;
  /** The batch before, of a rename. */
  from: string | null;
  /** The line at the bottom, given the batch's name. */
  line(name: string): string;
}

/** One action's words and requests. */
export interface NameForm<F extends Fields> {
  title: string;
  /** What the button says. */
  button: string;
  /** Said when the system would not make or rename the folder. */
  folderNotChanged: string;
  check(fields: F): Promise<Answer>;
}

export interface NameDialogEvents {
  done(done: Done): void;
  /** Refused because of what is on the disk or running now. */
  changedOutside(): void;
}

/** How long typing has to pause before the server is asked. */
export const PAUSE_MS = 250;

const PLAN_CHANGED =
  "The folders changed while this was open. Look again, then try once more.";

export class NameDialog<F extends Fields> {
  fields: F;
  /** The answer to the fields as they were when last asked. */
  answer = $state.raw<Answer>();
  /** Why the fields cannot be used, as the core said. */
  reason = $state.raw<Reason>();
  /** Why the last press did nothing, when no field is to blame. */
  failure = $state("");
  busy = $state(false);
  #touched = $state<Partial<Record<Field, boolean>>>({});

  /** Counts changes of the fields; an answer is to one of them. */
  #version = 0;
  #answered = -1;
  #timer: ReturnType<typeof setTimeout> | undefined;
  #closed = false;

  constructor(
    readonly form: NameForm<F>,
    fields: F,
    private readonly events: NameDialogEvents,
  ) {
    this.fields = $state({ ...fields });
    this.#check();
  }

  /** The user typed or chose *value*. */
  type(field: "date" | "title", value: string) {
    this.#touched[field] = true;
    this.change({ [field]: value } as Partial<F>);
  }

  /** The user chose *devices*. */
  chooseDevices(devices: Partial<F>) {
    this.#touched.device = true;
    this.change(devices);
  }

  /** The fields change without a word about any being wrong yet. */
  change(fields: Partial<F>) {
    Object.assign(this.fields, fields);
    this.failure = "";
    this.#version += 1;
    clearTimeout(this.#timer);
    this.#timer = setTimeout(() => this.#check(), PAUSE_MS);
  }

  /** The reason to show *at*: none for a field left alone and empty. */
  reasonAt(at: Place): string {
    const reason = this.reason;
    if (!reason || reason.at !== at) return "";
    const empty = at === "device" || ((at === "date" || at === "title") && !this.fields[at]);
    if (empty && !this.#touched[at as Field]) return "";
    return reason.message;
  }

  async #check() {
    const version = this.#version;
    let answer: Answer | undefined;
    let reason: Reason | undefined;
    let gone = false;
    try {
      answer = await this.form.check($state.snapshot(this.fields) as F);
    } catch (error) {
      reason = reasonOf(error);
      gone = isGone(error);
    }
    // A slow answer to older fields never replaces a newer one.
    if (version !== this.#version || this.#closed) return;
    this.#answered = version;
    this.answer = answer;
    this.reason = reason;
    if (gone) this.events.changedOutside();
  }

  /** Do what the fields say. Pressed twice, it is done once. */
  async press() {
    if (this.busy) return;
    this.busy = true;
    this.failure = "";
    clearTimeout(this.#timer);
    const shownNote = this.answer?.note ?? null;
    try {
      // A reason at no field may have passed by now: ask again.
      const passing = this.reason?.at === null;
      if (this.#answered !== this.#version || passing) await this.#check();
      this.#touched = { device: true, date: true, title: true };
      const answer = this.answer;
      if (!answer || answer.idle || this.#closed) return;
      // A note the dialog has not shown yet is read first: press again.
      if (answer.note && answer.note !== shownNote) return;
      try {
        this.events.done(await answer.run());
      } catch (error) {
        await this.#refused(error);
      }
    } finally {
      this.busy = false;
    }
  }

  async #refused(error: unknown) {
    if (!(error instanceof Refused)) {
      this.failure = problemOf(error).message;
      return;
    }
    if (error.kind === "FolderNotChanged") {
      this.failure = this.form.folderNotChanged;
      return;
    }
    // A check of a batch that is gone reports that itself.
    if (!isGone(error)) this.events.changedOutside();
    await this.#check();
    if (error.kind === "PlanChanged") this.failure = PLAN_CHANGED;
    else if (!this.reason) this.failure = sentence(error.message);
  }

  /** The dialog is gone: nothing more is shown or asked. */
  close() {
    this.#closed = true;
    clearTimeout(this.#timer);
  }
}

/** The folder the dialog is about is not what the tree shows. */
const isGone = (error: unknown) =>
  error instanceof Refused &&
  (error.kind === "NoSuchFolder" || error.kind === "NotABatch");

function reasonOf(error: unknown): Reason {
  if (!(error instanceof Refused)) {
    return { at: null, message: problemOf(error).message };
  }
  const at = error.kind === "NameTaken" ? "path" : error.part;
  return { at, message: sentence(error.message) };
}
