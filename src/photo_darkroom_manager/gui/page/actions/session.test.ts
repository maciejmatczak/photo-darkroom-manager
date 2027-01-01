import { expect, test, vi } from "vitest";

import { Refused } from "$server/api";
import type { RunGoingOnReply, RunState, TidyRunReply } from "$server/types";

import { archiving } from "./archive";
import type { ChangingAction, Previewed, RunReply } from "./changing";
import { publishing } from "./publish";
import { sampleReport, samplePreview, sampleRun, WALK } from "./sample-run";
import { Session } from "./session.svelte";
import { previewWords, tidy } from "./tidy";

const archive = archiving(() => []);

const state = (
  run: RunReply | null,
  closing: RunState["closing"] = "no",
): RunState => ({ run, closing });
const running = (more: Partial<TidyRunReply> = {}) => sampleRun(more);
const finished = (report = {}, more: Partial<TidyRunReply> = {}) =>
  sampleRun({
    phase: "finished",
    done: 31,
    report: sampleReport(report),
    ...more,
  });

function make(start: () => Promise<RunState> = async () => state(running())) {
  const previews = vi.fn(
    async (path: string, name: string): Promise<Previewed> => ({
      path,
      words: previewWords(samplePreview(), name),
      start,
    }),
  );
  const action: ChangingAction = { ...tidy, preview: previews };
  let going: RunGoingOnReply | null = null;
  const requests = {
    stopRun: vi.fn(async () => state(running({ stopping: true }))),
    dismissRun: vi.fn(async () => state(null)),
    answerClosing: vi.fn(async () => state(running(), "stopping")),
    readRunGoingOn: vi.fn(async () => going),
  };
  const events = { runEnded: vi.fn(), otherRunEnded: vi.fn() };
  const session = new Session(
    { tidy: action, publish: publishing(() => []), archive },
    requests,
    events,
  );
  return {
    session,
    action,
    previews,
    requests,
    events,
    other: (next: RunGoingOnReply | null) => (going = next),
  };
}

async function started(made = make()) {
  await made.session.openPreview(made.action, WALK, "2026-10 Walk");
  await made.session.start("stop");
  return made;
}

test("a clean run goes back where the user was, with a line", async () => {
  const { session, events } = await started();
  expect(session.view).toBe("run");

  session.receive(state(finished()));

  expect(session.view).toBe("home");
  expect(session.bar).toBe(true);
  expect(events.runEnded).toHaveBeenCalledTimes(1);
});

test("anything left undone shows the result instead", async () => {
  const { session } = await started();

  session.receive(state(finished({ skipped: 1 })));

  expect(session.view).toBe("result");
  expect(session.bar).toBe(false);
});

test("a run that ends while the user is elsewhere moves nothing", async () => {
  const { session, events } = await started();
  session.leave();

  session.receive(state(finished({ skipped: 1 })));
  session.receive(state(finished({ skipped: 1 })));

  expect(session.view).toBe("home");
  expect(session.bar).toBe(true);
  expect(events.runEnded).toHaveBeenCalledTimes(1);
  session.show();
  expect(session.view).toBe("result");
});

test("a run already over when the answer comes is treated the same", async () => {
  const { session } = await started(make(async () => state(finished())));

  expect(session.view).toBe("home");
});

test.each([
  ["a clean one goes back", {}, "home"],
  ["one with something left undone shows it", { skipped: 1 }, "result"],
])("a run over before its start is answered: %s", async (_, more, view) => {
  let answer = (_: RunState) => {};
  const made = make(() => new Promise((resolve) => (answer = resolve)));
  await made.session.openPreview(made.action, WALK, "2026-10 Walk");
  const starting = made.session.start("stop");

  made.session.receive(state(finished(more)));
  answer(state(running()));
  await starting;

  expect(made.session.view).toBe(view);
  expect(made.session.running).toBe(false);
  expect(made.events.runEnded).toHaveBeenCalledTimes(1);
});

test("a late event cannot take a run back, or bring a past one", async () => {
  const { session } = make();
  session.receive(state(finished({}, { id: "0" })));
  session.receive(state(running({ done: 4 })));
  expect(session.run?.id).toBe("1");

  // Sampled before that answer, delivered after it.
  session.receive(state(finished({}, { id: "0" })));
  session.receive(state(null));
  session.receive(state(running({ done: 2 })));

  expect(session.run).toMatchObject({ id: "1", done: 4 });
});

test("leaving the result forgets the run, here and on the server", async () => {
  const { session, requests } = await started();
  session.receive(state(finished({ skipped: 1 })));

  session.leave();
  session.receive(state(finished({ skipped: 1 })));

  expect(session.run).toBeNull();
  expect(requests.dismissRun).toHaveBeenCalledWith("1");
});

test("a running run is never dismissed by leaving its screen", async () => {
  const { session, requests } = await started();

  session.leave();
  session.dismiss();

  expect(requests.dismissRun).not.toHaveBeenCalled();
  expect(session.bar).toBe(true);
});

test("changed files show the new preview and say why", async () => {
  const made = make(async () => {
    throw new Refused({ kind: "PlanChanged", message: "changed", part: null });
  });

  await started(made);

  expect(made.previews).toHaveBeenCalledTimes(2);
  expect(made.previews).toHaveBeenLastCalledWith(WALK, "2026-10 Walk");
  expect(made.session.view).toBe("preview");
  expect(made.session.previewNote).toContain("changed since the preview");
  expect(made.session.startProblem).toBeUndefined();
});

test("any other no is said at the button, and nothing moves on", async () => {
  const made = make(async () => {
    throw new Refused({
      kind: "RunInProgress",
      message: "archive is running",
      part: null,
    });
  });

  await started(made);

  expect(made.session.view).toBe("preview");
  expect(made.session.startProblem?.title).toBe("Nothing was done");
  expect(made.requests.readRunGoingOn).toHaveBeenCalled();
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

test("our own run is not taken for another program's", async () => {
  const made = await started();
  made.other({ action: "tidy", since: new Date().toISOString() });

  await made.session.checkOtherRun();

  expect(made.session.lockReason()).toBe("Tidy is running");
  expect(made.events.otherRunEnded).not.toHaveBeenCalled();
});

test("the window staying open after a failure shows the result", async () => {
  const { session } = await started();
  session.leave();
  await session.answerClosing("stop");

  session.receive(state(finished({ not_reached: 3 }), "stopping"));
  session.receive(state(finished({ not_reached: 3 }), "no"));

  expect(session.view).toBe("result");
});
