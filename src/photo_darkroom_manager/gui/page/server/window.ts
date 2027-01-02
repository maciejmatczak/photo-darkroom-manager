// The window around the page, if there is one: what only it can do, and the
// question it puts when closed during a run. The other side is gui/bridge.py.
//
// pywebview hands the window's functions to the page after it has loaded and
// then says `pywebviewready`. A plain browser never does, so nothing here
// happens in one: there is no dialog to offer and no question to show.
//
// The closing state is read when the window is found, so also after a reload,
// and again when the window says it changed. Answers and reads go one after
// another, so an older state never follows a newer one.

export type Closing = "no" | "asking" | "stopping";
export type ClosingAnswer = "keep" | "stop";

/** The functions the window gives: all of them. */
export interface WindowFunctions {
  choose_folder(text: string): Promise<string | null>;
  closing_state(): Promise<Closing>;
  answer_closing(answer: ClosingAnswer): Promise<Closing>;
}

/** `window`, as far as this module needs it. */
export type Page = EventTarget & { pywebview?: { api?: WindowFunctions } };

export interface WindowHandlers {
  /** There is a window around the page. */
  there(): void;
  closing(state: Closing): void;
}

export interface AppWindow {
  /** The system's folder dialog, starting at *text*; `null`: none chosen. */
  chooseFolder(text: string): Promise<string | null>;
  answerClosing(answer: ClosingAnswer): Promise<void>;
  leave(): void;
}

const READY = "pywebviewready";
export const CLOSING_EVENT = "darkroom:closing";

export function joinWindow(
  handlers: WindowHandlers,
  page: Page = window as Page,
): AppWindow {
  let functions: WindowFunctions | undefined;
  let last: Promise<unknown> = Promise.resolve();

  function tell(ask: () => Promise<Closing>): Promise<void> {
    const told = last.then(ask).then((state) => handlers.closing(state));
    last = told.catch(() => {});
    return told;
  }

  const read = () => {
    // A window that is going away may not answer; there is nothing to show then.
    tell(() => functions!.closing_state()).catch(() => {});
  };

  function find() {
    const api = page.pywebview?.api;
    // pywebview makes the object before it fills it.
    if (functions || !api?.closing_state) return;
    functions = api;
    page.addEventListener(CLOSING_EVENT, read);
    handlers.there();
    read();
  }

  page.addEventListener(READY, find);
  find();

  const there = () => {
    if (!functions) throw new Error("There is no window.");
    return functions;
  };

  return {
    chooseFolder: async (text) => there().choose_folder(text),
    answerClosing: async (answer) => tell(() => there().answer_closing(answer)),
    leave() {
      page.removeEventListener(READY, find);
      page.removeEventListener(CLOSING_EVENT, read);
    },
  };
}
