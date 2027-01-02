// The jobs as the page knows them, from the events and from the answers to its
// requests: never an older state of one than it knew, whoever waits is told
// when one ended, and after the stream opens what may have been missed is
// read. Nothing else of the page asks the server about jobs.

import { Refused, type ChangeOf, type JobOf, type Kind } from "$server/api";
import type { JobReply, StartJobRequest } from "$server/types";

/** What the jobs are asked of the server with. */
export interface JobRequests {
  startJob(request: StartJobRequest): Promise<JobReply>;
  readCurrentJob(): Promise<JobReply | null>;
  /** `null`: the server does not remember it. */
  readJob(id: string): Promise<JobReply | null>;
  stopJob(id: string): Promise<JobReply>;
}

export type ReportOf<K extends Kind> = NonNullable<JobOf<K>["report"]>;

/** A change to carry out, as previewed. */
export interface Agreed<K extends Kind> {
  change: ChangeOf<K>;
  fingerprint: string;
}

const REMEMBERED = 20;
const PHASES = { checking: 0, working: 1, ended: 2 };

/** Whether *job* says more than *known*, or the same: not less. */
function isNews(job: JobReply, known: JobReply): boolean {
  if (known.phase === "ended") return false;
  if (job.phase !== known.phase) return PHASES[job.phase] > PHASES[known.phase];
  return job.done >= known.done && (job.stopping || !known.stopping);
}

interface Waiting {
  resolve(job: JobReply): void;
  reject(error: Error): void;
}

export class Jobs {
  /** The jobs heard of, the latest started last. */
  all = $state.raw<readonly JobReply[]>([]);

  #listeners: ((job: JobReply) => void)[] = [];
  #waiting = new Map<string, Waiting[]>();

  constructor(private readonly requests: JobRequests) {}

  /** *listener* is called with every job that has news. */
  subscribe(listener: (job: JobReply) => void) {
    this.#listeners.push(listener);
  }

  get(id: string): JobReply | undefined {
    return this.all.find((job) => job.id === id);
  }

  /** Takes in *job*; one not heard of before is put at *place*, else last. */
  receive(job: JobReply, place = this.all.length) {
    const at = this.all.findIndex((known) => known.id === job.id);
    if (at >= 0 && !isNews(job, this.all[at])) return;
    const all = [...this.all];
    if (at >= 0) all[at] = job;
    else all.splice(place, 0, job);
    this.all = all.slice(-REMEMBERED);
    for (const listener of this.#listeners) listener(job);
    if (job.phase !== "ended") return;
    for (const { resolve } of this.#waiting.get(job.id) ?? []) resolve(job);
    this.#waiting.delete(job.id);
  }

  /** Ask for a job; the answer is the job as it is known by then. */
  async start(request: StartJobRequest): Promise<JobReply> {
    const job = await this.requests.startJob(request);
    this.receive(job);
    return this.get(job.id) ?? job;
  }

  async stop(id: string) {
    this.receive(await this.requests.stopJob(id));
  }

  /** The job *id*, once it has ended. */
  ended(id: string): Promise<JobReply> {
    const job = this.get(id);
    if (job?.phase === "ended") return Promise.resolve(job);
    return new Promise((resolve, reject) => {
      const others = this.#waiting.get(id) ?? [];
      this.#waiting.set(id, [...others, { resolve, reject }]);
    });
  }

  /**
   * Carry out a change and wait for its end: its report. Without one it throws
   * why, a "no" and a folder that could not be made or renamed as `Refused`.
   */
  async carryOut<K extends Kind>({
    change,
    fingerprint,
  }: Agreed<K>): Promise<ReportOf<K>> {
    const { id } = await this.start({ change, fingerprint, on_clash: "stop" });
    const job = (await this.ended(id)) as JobOf<K>;
    const { error, report, outcome } = job;
    if (error) {
      const refused =
        outcome === "refused" || error.kind === "FolderNotChanged";
      throw refused ? new Refused(error) : new Error(error.message);
    }
    if (!report) throw new Error("It was stopped: nothing was changed.");
    return report as ReportOf<K>;
  }

  /**
   * The stream of events has opened: read the job under way or last, and those
   * not known to have ended, as their news may be missed.
   */
  async connected() {
    const before = this.all.length;
    const open = [
      ...this.all.filter((job) => job.phase !== "ended").map((job) => job.id),
      ...this.#waiting.keys(),
    ];
    try {
      const current = await this.requests.readCurrentJob();
      // An ended one is older than any heard of while it was being read.
      if (current) {
        this.receive(current, current.phase === "ended" ? before : undefined);
      }
      for (const id of new Set(open)) {
        if (this.get(id)?.phase === "ended") continue;
        const job = await this.requests.readJob(id);
        if (job) this.receive(job);
        else this.#forget(id);
      }
    } catch {
      // The server is gone again: the next opening reads.
    }
  }

  /** The server does not know the job any more. */
  #forget(id: string) {
    this.all = this.all.filter((job) => job.id !== id);
    for (const { reject } of this.#waiting.get(id) ?? []) {
      reject(new Error("What became of it is not known any more."));
    }
    this.#waiting.delete(id);
  }
}
