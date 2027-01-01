// The settings as a form: the texts typed, what the server says is wrong with
// them, and saving. Each question is asked after a short pause, and the last
// one wins: an answer to older texts is dropped. The showroom and archive are
// looked at apart, since that can take long, and holds up nothing. It knows no
// rule about settings: the core says what is a problem and what a warning.

import { Refused } from "$server/api";
import type {
  AreaLook,
  ChosenFolderReply,
  SaveSettingsReply,
  SettingsFormReply,
  SettingTexts,
  TextsChecked,
} from "$server/types";

import { problemOf, sentence } from "./problem-words";

export type Field = keyof SettingTexts;
export type FolderField = "darkroom" | "showroom" | "archive";
export type LookedAt = "showroom" | "archive";

/** In the order they are on the screen; the focus goes to the first at fault. */
export const FIELDS: Field[] = [
  "darkroom",
  "showroom",
  "archive",
  "devices",
  "cull_command",
  "edit_command",
  "transfer",
];
const LOOKED_AT: LookedAt[] = ["showroom", "archive"];
export const BUILTIN_TRANSFER = "builtin";

/** How long typing has to pause before the server is asked. */
export const PAUSE_MS = 250;

export interface SettingsRequests {
  check(texts: SettingTexts, signal: AbortSignal): Promise<TextsChecked>;
  look(
    area: LookedAt,
    texts: SettingTexts,
    signal: AbortSignal,
  ): Promise<AreaLook>;
  save(texts: SettingTexts): Promise<SaveSettingsReply>;
  chooseFolder(text: string): Promise<ChosenFolderReply>;
}

export interface SettingsEvents {
  /** Stored; *warnings* are the ones that remain, by setting. */
  saved(reply: SaveSettingsReply, warnings: Record<string, string>): void;
  /** Refused because of a run under way. */
  runFound(): void;
}

interface Looked {
  /** The texts it is about. */
  about: string;
  answer: AreaLook;
}

export class SettingsForm {
  texts: SettingTexts;
  saving = $state(false);
  choosing = $state(false);
  /** Why the last press did nothing, when no field is to blame. */
  failure = $state("");

  #loaded: SettingTexts;
  #checked = $state.raw<TextsChecked>({ problems: {}, warnings: {} });
  #looked = $state.raw<Partial<Record<LookedAt, Looked>>>({});
  #touched = $state<Partial<Record<Field, boolean>>>({});
  #attempted = $state(false);

  /** Counts changes of the texts; a check's answer is to one of them. */
  #version = 0;
  #checkTimer: ReturnType<typeof setTimeout> | undefined;
  #checkAsked: AbortController | undefined;
  #lookTimer: Partial<Record<LookedAt, ReturnType<typeof setTimeout>>> = {};
  #lookAsked: Partial<Record<LookedAt, AbortController>> = {};
  #closed = false;

  /** Nothing is stored yet, or nothing of it could be read. */
  readonly startsEmpty: boolean;
  readonly stored: boolean;
  readonly file: string;
  readonly unreadable: string | null;
  readonly canChooseFolder: boolean;

  constructor(
    reply: SettingsFormReply,
    private readonly requests: SettingsRequests,
    private readonly events: SettingsEvents,
  ) {
    this.#loaded = { ...reply.texts };
    this.texts = $state({ ...reply.texts });
    this.#checked = reply.checked;
    this.stored = reply.stored;
    this.startsEmpty = !reply.stored || reply.unreadable !== null;
    this.file = reply.file;
    this.unreadable = reply.unreadable;
    this.canChooseFolder = reply.can_choose_folder;
    for (const area of LOOKED_AT) this.#look(area);
  }

  /** Something differs from what is stored. */
  get changed(): boolean {
    return FIELDS.some((field) => this.texts[field] !== this.#loaded[field]);
  }

  type(field: Field, text: string) {
    if (this.#closed || this.saving) return;
    this.#touched[field] = true;
    this.texts[field] = text;
    this.failure = "";
    this.#version += 1;
    clearTimeout(this.#checkTimer);
    this.#checkAsked?.abort();
    this.#checkTimer = setTimeout(() => this.#check(), PAUSE_MS);
    // A link is judged against the darkroom, so that one concerns both.
    for (const area of LOOKED_AT) {
      if (field !== area && field !== "darkroom") continue;
      clearTimeout(this.#lookTimer[area]);
      this.#lookAsked[area]?.abort();
      this.#lookTimer[area] = setTimeout(() => this.#look(area), PAUSE_MS);
    }
  }

  useBuiltinTransfer() {
    this.type("transfer", BUILTIN_TRANSFER);
  }

  /** The system's folder dialog, for one field. */
  async choose(field: FolderField) {
    if (this.choosing || this.saving) return;
    this.choosing = true;
    this.failure = "";
    try {
      const { path } = await this.requests.chooseFolder(this.texts[field]);
      if (path !== null) this.type(field, path);
    } catch (error) {
      this.failure = problemOf(error).message;
    } finally {
      this.choosing = false;
    }
  }

  /** Why *field* cannot be saved, to show; empty when nothing is to be said. */
  problemOf(field: Field): string {
    const problem =
      this.#checked.problems[field] ?? this.#lookOf(field)?.problem ?? "";
    // An empty field left alone at the start is not yet a mistake.
    const leftAlone =
      this.startsEmpty &&
      !this.#attempted &&
      !this.#touched[field] &&
      !this.texts[field];
    return leftAlone ? "" : problem;
  }

  warningOf(field: Field): string {
    return (
      this.#checked.warnings[field] ?? this.#lookOf(field)?.warning ?? ""
    );
  }

  /**
   * Store the texts. Returns the first field at fault, to put the focus on,
   * when nothing was stored because of one.
   */
  async save(): Promise<Field | undefined> {
    if (this.saving || this.choosing || this.#closed) return;
    this.saving = true;
    this.#attempted = true;
    this.failure = "";
    // A link into the darkroom, found by looking, stops a save too.
    const linked = LOOKED_AT.find((area) => this.#lookOf(area)?.problem);
    try {
      if (linked) return linked;
      const reply = await this.requests.save({ ...this.texts });
      if (!reply.saved) {
        clearTimeout(this.#checkTimer);
        this.#checkAsked?.abort();
        this.#version += 1;
        this.#checked = { problems: reply.problems, warnings: reply.warnings };
        return FIELDS.find((field) => reply.problems[field]);
      }
      const warnings = this.#remaining(reply.warnings);
      this.close();
      this.events.saved(reply, warnings);
    } catch (error) {
      if (error instanceof Refused && error.kind === "RunInProgress") {
        this.failure = sentence(error.message);
        this.events.runFound();
      } else if (
        error instanceof Refused &&
        error.kind === "SettingsNotWritten"
      ) {
        this.failure = `The settings file could not be written: ${error.message}. Nothing changed.`;
      } else {
        this.failure = problemOf(error).message;
      }
    } finally {
      this.saving = false;
    }
  }

  /** The form is gone: nothing more is asked or shown. */
  close() {
    this.#closed = true;
    clearTimeout(this.#checkTimer);
    this.#checkAsked?.abort();
    for (const area of LOOKED_AT) {
      clearTimeout(this.#lookTimer[area]);
      this.#lookAsked[area]?.abort();
    }
  }

  /** The warnings of the save, and what looking found, if it did already. */
  #remaining(warnings: Record<string, string>): Record<string, string> {
    const all = { ...warnings };
    for (const area of LOOKED_AT) {
      const warning = this.#lookOf(area)?.warning;
      if (warning) all[area] = warning;
    }
    return all;
  }

  /** What looking found about the text the field has now. */
  #lookOf(field: Field): AreaLook | undefined {
    if (field !== "showroom" && field !== "archive") return undefined;
    const looked = this.#looked[field];
    return looked?.about === this.#about(field) ? looked.answer : undefined;
  }

  #about = (area: LookedAt) =>
    JSON.stringify([this.texts.darkroom, this.texts[area]]);

  async #check() {
    const version = this.#version;
    this.#checkAsked = new AbortController();
    try {
      const checked = await this.requests.check(
        { ...this.texts },
        this.#checkAsked.signal,
      );
      if (version === this.#version && !this.#closed) this.#checked = checked;
    } catch {
      // Saving asks again, and says what is wrong then.
    }
  }

  async #look(area: LookedAt) {
    const about = this.#about(area);
    const asked = new AbortController();
    this.#lookAsked[area] = asked;
    if (!this.texts[area].trim()) return;
    try {
      const answer = await this.requests.look(
        area,
        { ...this.texts },
        asked.signal,
      );
      if (about !== this.#about(area) || this.#closed) return;
      this.#looked = { ...this.#looked, [area]: { about, answer } };
    } catch {
      // Only a warning is lost.
    }
  }
}
