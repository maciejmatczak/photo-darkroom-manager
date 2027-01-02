import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Refused } from "$server/api";
import type {
  JobReply,
  RunGoingOnReply,
  StartJobRequest,
  TidyJob,
} from "$server/types";

import { archive } from "./archive";
import type { ChangingAction, Previewed } from "./changing";
import { Jobs } from "./jobs.svelte";
import { publish } from "./publish";
import { sampleReport, samplePreview, sampleRun, WALK } from "./sample-run";
import { Session, SLOW_CHECK_MS, type Memory } from "./session.svelte";
import { previewWords, tidy } from "./tidy";

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

const checking = (more: Partial<TidyJob> = {}) =>
  sampleRun({ phase: "checking", total: 0, ...more });
const working = (more: Partial<TidyJob> = {}) => sampleRun(more);
const finished = (report = {}, more: Partial<TidyJob> = {}) =>
  sampleRun({
    phase: "ended",
    outcome: "done",
    done: 31,
    report: sampleReport(report),
    ...more,
  });
const refused = (kind: string, more: Partial<TidyJob> = {}) =>
  sampleRun({
    phase: "ended",
    outcome: "refused",
    total: 0,
    error: { kind, message: "the core said no", part: null },
    ...more,
  });
const stopped = (more: Partial<TidyJob> = {}) =>
  sampleRun({ phase: "ended", outcome: "stopped", total: 0, ...more });

function memory(kept = new Map<string, string>()): Memory {
  return {
    getItem: (key) => kept.get(key) ?? null,
    setItem: (key, value) => void kept.set(key, value),
  };
}

function make(
  startJob: (request: StartJobRequest) => Promise<JobReply> = async () =>
    checking(),
  kept = memory(),
) {
  const previews = vi.fn(
    async (path: string, name: string): Promise<Previewed> => ({
      path,
      words: previewWords(samplePreview(), name),
      start: () => ({
        change: { kind: "tidy", path },
        fingerprint: "abc",
        on_clash: "stop",
      }),
    }),
  );
  const action: ChangingAction = { ...tidy, preview: previews };
  let going: RunGoingOnReply | null = null;
  const server = {
    startJob: vi.fn(startJob),
    readCurrentJob: vi.fn(async () => null),
    readJob: vi.fn(async () => null),
    stopJob: vi.fn(async () => checking({ stopping: true })),
  };
  const requests = {
    answerClosing: vi.fn(async () => {}),
    readRunGoingOn: vi.fn(async () => going),
  };
  const events = { runEnded: vi.fn(), otherRunEnded: vi.fn() };
  const jobs = new Jobs(server);
  const session = new Session(
    { tidy: action, publish, archive },
    jobs,
    requests,
    events,
    kept,
  );
  return {
    session,
    jobs,
    action,
    previews,
    server,
    requests,
    events,
    other: (next: RunGoingOnReply | null) => (going = next),
  };
}

/** A preview whose button was pressed, with the job answered as checking. */
async function asked(made = make()) {
  await made.session.openPreview(made.action, WALK, "2026-10 Walk");
  await made.session.start("stop");
  return made;
}

/** The same, and the job is moving files. */
async function started(made = make()) {
  await asked(made);
  made.jobs.receive(working());
  return made;
}

test("the preview waits with its button busy while the files are checked", async () => {
  const { session } = await asked();

  expect(session.view).toBe("preview");
  expect(session.starting).toBe(true);
  expect(session.bar).toBe(false);
  expect(session.lockReason()).toBe("Tidy is running");
});

test("long checking goes to the run's screen", async () => {
  const { session } = await asked();

  vi.advanceTimersByTime(SLOW_CHECK_MS - 1);
  expect(session.view).toBe("preview");
  vi.advanceTimersByTime(1);

  expect(session.view).toBe("run");
  expect(session.run?.phase).toBe("checking");
});

test("work that begins at once goes there without waiting", async () => {
  const { session } = await started();

  expect(session.view).toBe("run");
  expect(session.starting).toBe(false);
});

test("a clean run goes back where the user was, with a line", async () => {
  const { session, jobs, events } = await started();

  jobs.receive(finished());

  expect(session.view).toBe("home");
  expect(session.bar).toBe(true);
  expect(events.runEnded).toHaveBeenCalledTimes(1);
});

test("anything left undone shows the result instead", async () => {
  const { session, jobs } = await started();

  jobs.receive(finished({ skipped: 1 }));

  expect(session.view).toBe("result");
  expect(session.bar).toBe(false);
});

test("a run that ends while the user is elsewhere moves nothing", async () => {
  const { session, jobs, events } = await started();
  session.leave();

  jobs.receive(finished({ skipped: 1 }));
  jobs.receive(finished({ skipped: 1 }));

  expect(session.view).toBe("home");
  expect(session.bar).toBe(true);
  expect(events.runEnded).toHaveBeenCalledTimes(1);
  session.show();
  expect(session.view).toBe("result");
});

test.each([
  ["a clean one goes back", {}, "home"],
  ["one with something left undone shows it", { skipped: 1 }, "result"],
])("a run over before its start is answered: %s", async (_, more, view) => {
  let answer = (_: JobReply) => {};
  const made = make(() => new Promise((resolve) => (answer = resolve)));
  await made.session.openPreview(made.action, WALK, "2026-10 Walk");
  const starting = made.session.start("stop");

  made.jobs.receive(finished(more));
  expect(made.session.view).toBe("preview");
  answer(checking());
  await starting;

  expect(made.session.view).toBe(view);
  expect(made.session.running).toBe(false);
  expect(made.events.runEnded).toHaveBeenCalledTimes(1);
});

test("a late event cannot take a run back, or bring a past one", () => {
  const { session, jobs } = make();
  jobs.receive(finished({}, { id: "0" }));
  jobs.receive(working({ done: 4 }));
  expect(session.run?.id).toBe("1");

  jobs.receive(finished({}, { id: "0" }));
  jobs.receive(working({ done: 2 }));

  expect(session.run).toMatchObject({ id: "1", done: 4 });
});

test("the run under way is shown, though an older one's end comes after", () => {
  const { session, jobs } = make();

  jobs.receive(working({ id: "2" }));
  jobs.receive(finished({}, { id: "1" }));

  expect(session.run?.id).toBe("2");
  expect(session.running).toBe(true);
});

test("changed files show the new preview and say why", async () => {
  const made = await asked();

  made.jobs.receive(refused("PlanChanged"));
  await vi.waitFor(() =>
    expect(made.session.previewNote).toContain("changed since the preview"),
  );

  expect(made.previews).toHaveBeenCalledTimes(2);
  expect(made.previews).toHaveBeenLastCalledWith(WALK, "2026-10 Walk");
  expect(made.session.view).toBe("preview");
  expect(made.session.startProblem).toBeUndefined();
  expect(made.session.starting).toBe(false);
  expect(made.session.run).toBeNull();
  expect(made.events.runEnded).not.toHaveBeenCalled();
});

test("any other no is said at the button, also from the run's screen", async () => {
  const made = await asked();
  vi.advanceTimersByTime(SLOW_CHECK_MS);
  expect(made.session.view).toBe("run");

  made.jobs.receive(refused("StoppedOnClashes"));

  expect(made.session.view).toBe("preview");
  expect(made.session.starting).toBe(false);
  expect(made.session.startProblem).toEqual({
    title: "Nothing was done",
    message: "The core said no",
  });
  expect(made.session.choice).toBe("stop");
});

test("a no to asking at all is said at the button", async () => {
  const made = make(async () => {
    throw new Refused({
      kind: "RunInProgress",
      message: "archive is running",
      part: null,
    });
  });

  await asked(made);

  expect(made.session.view).toBe("preview");
  expect(made.session.startProblem?.title).toBe("Nothing was done");
  expect(made.requests.readRunGoingOn).toHaveBeenCalled();
});

test("stopping while it checks goes back, and says nothing changed", async () => {
  const made = await asked();
  vi.advanceTimersByTime(SLOW_CHECK_MS);

  await made.session.stop();
  expect(made.server.stopJob).toHaveBeenCalledWith("1");
  expect(made.session.run?.stopping).toBe(true);
  made.jobs.receive(stopped());

  expect(made.session.view).toBe("home");
  expect(made.session.notice).toBe(
    "Tidy of 2026-10 Walk stopped. Nothing was changed.",
  );
  expect(made.session.noticeIsTrouble).toBe(false);
  expect(made.session.bar).toBe(false);
});

test("a no to a preview that was left is said in a line", async () => {
  const made = await asked();
  made.session.leave();

  made.jobs.receive(refused("PlanChanged"));

  expect(made.session.view).toBe("home");
  expect(made.session.notice).toContain("the files changed since the preview");
  expect(made.session.noticeIsTrouble).toBe(true);
  expect(made.previews).toHaveBeenCalledTimes(1);
});

test("slow checking does not pull the user back from elsewhere", async () => {
  const { session } = await asked();
  session.leave();

  vi.advanceTimersByTime(SLOW_CHECK_MS);

  expect(session.view).toBe("home");
  expect(session.bar).toBe(true);
});

test("a job that came to nothing leaves the result before it", async () => {
  const made = await started();
  made.jobs.receive(finished());

  made.jobs.receive(checking({ id: "2" }));
  expect(made.session.run?.id).toBe("2");
  made.jobs.receive(refused("PlanChanged", { id: "2" }));

  expect(made.session.run?.id).toBe("1");
});

test("another client's run is followed, and watched from the bar", () => {
  const { session, jobs, events } = make();

  jobs.receive(working({ done: 3 }));
  expect(session.bar).toBe(true);
  expect(session.view).toBe("home");
  expect(session.lockReason()).toBe("Tidy is running");
  session.show();
  jobs.receive(finished());

  expect(session.view).toBe("home");
  expect(events.runEnded).toHaveBeenCalledTimes(1);
});

test("a rename under way locks changing, and is not in the bar", () => {
  const { session, jobs, events } = make();

  jobs.receive({
    id: "7",
    kind: "rename",
    path: "2026/2026-10 Walk",
    name: "2026-10 Walk",
    phase: "working",
    done: 0,
    total: 0,
    current: null,
    stopping: false,
    outcome: null,
    error: null,
    report: null,
  });

  expect(session.lockReason()).toBe("A batch is being renamed");
  expect(session.bar).toBe(false);
  expect(events.runEnded).not.toHaveBeenCalled();
});

test("a result put away stays away, also after a reload", async () => {
  const kept = new Map<string, string>();
  const made = await started(make(undefined, memory(kept)));
  made.jobs.receive(finished({ skipped: 1 }));

  made.session.leave();
  made.jobs.receive(finished({ skipped: 1 }));

  expect(made.session.run).toBeNull();
  const reloaded = make(undefined, memory(kept));
  reloaded.jobs.receive(finished({ skipped: 1 }));
  expect(reloaded.session.run).toBeNull();
  expect(reloaded.session.bar).toBe(false);
});

test("a running run is never put away by leaving its screen", async () => {
  const kept = new Map<string, string>();
  const made = await started(make(undefined, memory(kept)));

  made.session.leave();
  made.session.dismiss();

  expect(kept.size).toBe(0);
  expect(made.session.bar).toBe(true);
});

test("a result stays on its screen when another run begins", async () => {
  const made = await started();
  made.jobs.receive(finished({ skipped: 1 }));

  made.jobs.receive(working({ id: "2" }));
  expect(made.session.view).toBe("result");
  expect(made.session.resultRun?.id).toBe("1");
  made.session.leave();

  expect(made.session.run?.id).toBe("2");
});

test("another program's run locks changing until it is seen to end", async () => {
  const made = make();
  made.other({ action: "archive", since: new Date().toISOString() });
  await made.session.checkOtherRun();
  expect(made.session.lockReason()).toContain("archiving since");

  made.other(null);
  await made.session.checkOtherRun();

  expect(made.session.lockReason()).toBe("");
  expect(made.events.otherRunEnded).toHaveBeenCalledTimes(1);
});

test("our own job is not taken for another program's", async () => {
  const made = await started();
  made.other({ action: "tidy", since: new Date().toISOString() });

  await made.session.checkOtherRun();

  expect(made.session.lockReason()).toBe("Tidy is running");
  expect(made.events.otherRunEnded).not.toHaveBeenCalled();
});

test("an answer to the closing question goes to the window", async () => {
  const made = await started();

  await made.session.answerClosing("keep");

  expect(made.requests.answerClosing).toHaveBeenCalledWith("keep");
});

const failed = () => finished({ not_reached: 3 }, { outcome: "failed" });

test("the window staying open after a failure shows the result", async () => {
  const made = await started();
  made.session.leave();
  made.session.closingIs("stopping");

  made.jobs.receive(failed());
  made.session.closingIs("no");

  expect(made.session.view).toBe("result");
});

test("the window may say so before the run's end is heard of", async () => {
  const made = await started();
  made.session.leave();
  made.session.closingIs("stopping");

  made.session.closingIs("no");
  expect(made.session.view).toBe("home");
  made.jobs.receive(failed());

  expect(made.session.view).toBe("result");
});
