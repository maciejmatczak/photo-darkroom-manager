// The darkroom as the page shows it: the tree last taken from the server, of
// the device asked for, and whether it is being read. The server answers at
// once with what is known. The tree shown is replaced only by one of another
// version or device, so it stays while nothing is known, a reading fails or
// another device's tree is on its way; an answer for a device no longer asked
// for is never shown. Beside the tree, one batch may be wanted of all devices,
// for its page.

import { Refused, type TreeOf } from "$server/api";
import type { FolderWithActions, TreeReply } from "$server/types";

import { treeNews } from "./tree-news";

export interface DarkroomRequests {
  readTree(of?: TreeOf): Promise<TreeReply>;
  /** Ask for the folder at *path* to be read again; "": everything. */
  refresh(path: string): Promise<unknown>;
}

/** One batch of all devices; `folder` is `null` when it is gone. */
export interface BatchBeside {
  path: string;
  folder: FolderWithActions | null;
}

/** What one round of requests gave. */
interface Answer {
  /** The device that `reply` is of. */
  device: string | null;
  reply: TreeReply;
  batch?: BatchBeside & { version: number | undefined };
}

const words = (error: unknown) =>
  error instanceof Error ? error.message : String(error);

export class ShownDarkroom {
  tree = $state.raw<FolderWithActions>();
  /** The device that `tree` is of; `null`: all of them. */
  device = $state<string | null>(null);
  /** The devices to choose from. */
  devices = $state.raw<string[]>([]);
  /** With a device: how many batches have it, and how many are hidden. */
  found = $state(0);
  hidden = $state(0);
  /** The batch watched; `undefined` until it is taken. */
  batch = $state.raw<BatchBeside>();
  /** Why it could not be read, or asked for; empty: nothing went wrong. */
  problem = $state("");

  /** What the user chose; `undefined`: nothing, so the main device. */
  #chosen = $state<string | null>();
  /** The main device; `undefined`: not known yet, so nothing is asked for. */
  #main = $state<string | null>();
  #switching = $state.raw<{ to: string | null }>();
  /** What the server last said about reading. */
  #reading = $state(false);
  /** Refreshes asked for and not yet answered with the tree. */
  #asking = $state(0);
  #version: number | undefined;
  #watched: string | null = null;
  #batchVersion: number | undefined;
  /** Grows when what is shown is forgotten. */
  #forgotten = 0;
  /** The last take asked for, and the one still waiting for its turn. */
  #last: Promise<void> = Promise.resolve();
  #next: Promise<void> | undefined;
  #then: (() => void)[] = [];
  #news = treeNews(() => void this.take());
  readonly #waits: boolean;

  /** *waitsForDevice*: ask for no tree before `startWith` said for which. */
  constructor(
    private readonly requests: DarkroomRequests,
    { waitsForDevice = false } = {},
  ) {
    this.#waits = waitsForDevice;
    this.#main = waitsForDevice ? undefined : null;
  }

  get reading(): boolean {
    return this.#asking > 0 || this.#reading;
  }

  /** Whether it is known which device to ask for. */
  get started(): boolean {
    return this.#chosen !== undefined || this.#main !== undefined;
  }

  /** The device asked for, whether its tree is there yet or not. */
  get wanted(): string | null {
    return (this.#chosen === undefined ? this.#main : this.#chosen) ?? null;
  }

  /** The device chosen whose tree is on its way; `undefined`: none is. */
  get switchingTo(): string | null | undefined {
    return this.#switching?.to;
  }

  /** The main device, shown while the user has chosen none. */
  startWith(main: string | null) {
    const before = this.wanted;
    this.#main = main;
    if (this.tree && this.wanted !== before) void this.take();
  }

  /** Show what *device* sees; `null`: all. Done once that is shown. */
  choose(device: string | null): Promise<void> {
    this.#chosen = device;
    this.#switching = device === this.device ? undefined : { to: device };
    return this.take();
  }

  /** Keep the batch at *path* of all devices too; `null`: none. */
  watch(path: string | null) {
    if (path === this.#watched) return;
    this.#watched = path;
    this.batch = undefined;
    if (path !== null) void this.take();
  }

  /** The batch at *from* is at *to* now: go on watching it there. */
  renamed(from: string, to: string) {
    if (this.#watched === from) this.#watched = to;
  }

  /** The server says the darkroom has changed: take it a moment later. */
  changed() {
    this.#news.changed();
  }

  /**
   * Take what the server has now, by a request made after this call. Requests
   * go one at a time, so an older answer never lands on a newer one. *then*
   * runs once it is taken, before the new tree is drawn. Never throws.
   */
  take(then?: () => void): Promise<void> {
    this.#news.covered();
    if (then) this.#then.push(then);
    this.#next ??= this.#last.then(() => {
      this.#next = undefined;
      return this.#fetch();
    });
    this.#last = this.#next;
    return this.#next;
  }

  /**
   * Have the folder at *path* read again ("": everything) and take the tree.
   * It is `reading` until the server says that no reading is left.
   */
  async refresh(path = "") {
    this.#asking += 1;
    try {
      await this.requests.refresh(path);
      await this.take();
    } catch (error) {
      this.problem = words(error);
    } finally {
      this.#asking -= 1;
    }
  }

  /** Another server's versions say nothing about the tree shown. */
  reconnected() {
    this.#version = undefined;
    this.#batchVersion = undefined;
  }

  /** Nothing of what is shown or was chosen stays. */
  forget() {
    this.#news.covered();
    this.#forgotten += 1;
    this.#then = [];
    this.#version = undefined;
    this.#reading = false;
    this.#chosen = undefined;
    this.#main = this.#waits ? undefined : null;
    this.#switching = undefined;
    this.#watched = null;
    this.batch = undefined;
    this.tree = undefined;
    this.device = null;
    this.devices = [];
    this.found = 0;
    this.hidden = 0;
    this.problem = "";
  }

  async #fetch() {
    if (!this.started) return;
    const forgotten = this.#forgotten;
    const then = this.#then.splice(0);
    try {
      let asked: string | null;
      let watched: string | null;
      let answer: Answer;
      do {
        asked = this.wanted;
        watched = this.#watched;
        answer = await this.#read(asked, watched);
        if (forgotten !== this.#forgotten) return;
      } while (asked !== this.wanted || watched !== this.#watched);
      this.#show(answer);
      if (this.#switching?.to === asked) this.#switching = undefined;
      then.forEach((run) => run());
    } catch (error) {
      if (forgotten !== this.#forgotten) return;
      this.#reading = false;
      this.#switching = undefined;
      this.problem = words(error);
    }
  }

  async #read(
    device: string | null,
    watched: string | null,
  ): Promise<Answer> {
    let reply = await this.requests.readTree({ device });
    // A device that is no longer there: all of them are shown.
    if (device !== null && reply.tree && !reply.devices.includes(device)) {
      device = null;
      reply = await this.requests.readTree({ device });
    }
    const batch = watched === null ? undefined : await this.#readBatch(watched);
    return { device, reply, batch };
  }

  async #readBatch(path: string) {
    try {
      const { tree, version } = await this.requests.readTree({ path });
      return tree ? { path, folder: tree, version } : undefined;
    } catch (error) {
      if (!(error instanceof Refused && error.kind === "NoSuchFolder")) {
        throw error;
      }
      return { path, folder: null, version: undefined };
    }
  }

  /** Nothing is set that is as it was, so nothing is drawn again for it. */
  #show({ device, reply, batch }: Answer) {
    this.#reading = reply.reading;
    this.problem = reply.problem ?? "";
    const news = reply.version !== this.#version || device !== this.device;
    if (reply.tree && news) {
      this.tree = reply.tree;
      this.device = device;
      this.devices = reply.devices;
      this.found = reply.found;
      this.hidden = reply.hidden;
      this.#version = reply.version;
    }
    if (!batch) return;
    const { path, folder, version } = batch;
    const same =
      this.batch?.path === path &&
      (folder === null
        ? this.batch.folder === null
        : version === this.#batchVersion);
    if (!same) {
      this.batch = { path, folder };
      this.#batchVersion = version;
    }
  }
}
