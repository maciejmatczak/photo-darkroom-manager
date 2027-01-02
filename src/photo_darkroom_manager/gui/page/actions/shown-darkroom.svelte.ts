// The darkroom as the page shows it: the tree last taken from the server, and
// whether it is being read. The server answers at once with what is known; the
// tree shown is replaced only by one of another version, and stays while
// nothing is known or a reading fails.

import type { FolderWithActions, TreeReply } from "$server/types";

import { treeNews } from "./tree-news";

export interface DarkroomRequests {
  readTree(): Promise<TreeReply>;
  /** Ask for the folder at *path* to be read again; "": everything. */
  refresh(path: string): Promise<unknown>;
}

const words = (error: unknown) =>
  error instanceof Error ? error.message : String(error);

export class ShownDarkroom {
  tree = $state.raw<FolderWithActions>();
  /** Why it could not be read, or asked for; empty: nothing went wrong. */
  problem = $state("");

  /** What the server last said about reading. */
  #reading = $state(false);
  /** Refreshes asked for and not yet answered with the tree. */
  #asking = $state(0);
  #version: number | undefined;
  /** Grows when what is shown is forgotten. */
  #forgotten = 0;
  /** The last take asked for, and the one still waiting for its turn. */
  #last: Promise<void> = Promise.resolve();
  #next: Promise<void> | undefined;
  #then: (() => void)[] = [];
  #news = treeNews(() => void this.take());

  constructor(private readonly requests: DarkroomRequests) {}

  get reading(): boolean {
    return this.#asking > 0 || this.#reading;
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
  }

  /** Nothing of what is shown stays. */
  forget() {
    this.#news.covered();
    this.#forgotten += 1;
    this.#then = [];
    this.#version = undefined;
    this.#reading = false;
    this.tree = undefined;
    this.problem = "";
  }

  async #fetch() {
    const forgotten = this.#forgotten;
    const then = this.#then.splice(0);
    try {
      const reply = await this.requests.readTree();
      if (forgotten !== this.#forgotten) return;
      this.#reading = reply.reading;
      this.problem = reply.problem ?? "";
      if (reply.tree && reply.version !== this.#version) {
        this.tree = reply.tree;
        this.#version = reply.version;
      }
      then.forEach((run) => run());
    } catch (error) {
      if (forgotten !== this.#forgotten) return;
      this.#reading = false;
      this.problem = words(error);
    }
  }
}
