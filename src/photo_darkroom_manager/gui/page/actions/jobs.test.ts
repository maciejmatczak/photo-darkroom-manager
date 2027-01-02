import { expect, test, vi } from "vitest";

import { Refused } from "$server/api";
import type { JobReply, NewBatchJob, StartJobRequest } from "$server/types";

import { Jobs, type JobRequests } from "./jobs.svelte";
import { sampleReport, sampleRun, WALK } from "./sample-run";

const checking = (id = "1") => sampleRun({ id, phase: "checking", total: 0 });
const working = (done = 0, id = "1") => sampleRun({ id, done });
const ended = (id = "1") =>
  sampleRun({
    id,
    phase: "ended",
    outcome: "done",
    done: 31,
    report: sampleReport(),
  });

const REQUEST: StartJobRequest = {
  change: { kind: "tidy", path: WALK },
  fingerprint: "abc",
  on_clash: "stop",
};

function make(server: Partial<JobRequests> = {}) {
  const requests = {
    startJob: vi.fn(server.startJob ?? (async () => checking())),
    readCurrentJob: vi.fn(server.readCurrentJob ?? (async () => null)),
    readJob: vi.fn(server.readJob ?? (async () => null)),
    stopJob: vi.fn(server.stopJob ?? (async () => checking())),
  };
  const jobs = new Jobs(requests);
  const heard: JobReply[] = [];
  jobs.subscribe((job) => heard.push(job));
  return { jobs, requests, heard };
}

const ids = (jobs: Jobs) => jobs.all.map((job) => job.id);

test("news of a job takes it on, never back", () => {
  const { jobs, heard } = make();

  jobs.receive(working(4));
  // Late, and out of order.
  jobs.receive(checking());
  jobs.receive(working(2));
  jobs.receive({ ...working(6), stopping: true });
  jobs.receive(working(6));
  expect(jobs.get("1")).toMatchObject({ done: 6, stopping: true });

  jobs.receive(ended());
  jobs.receive({ ...working(31), stopping: true });
  jobs.receive(ended());

  expect(jobs.get("1")?.phase).toBe("ended");
  expect(heard.map((job) => job.phase)).toEqual(["working", "working", "ended"]);
});

test("the same news twice is one job", () => {
  const { jobs } = make();

  jobs.receive(working(4));
  jobs.receive(working(4));

  expect(ids(jobs)).toEqual(["1"]);
});

test("an answer that comes after the news of the end changes nothing", async () => {
  let answer = (_: JobReply) => {};
  const made = make({
    startJob: () => new Promise((resolve) => (answer = resolve)),
  });
  const starting = made.jobs.start(REQUEST);

  made.jobs.receive(working(3));
  made.jobs.receive(ended());
  answer(checking());

  expect((await starting).phase).toBe("ended");
  await expect(made.jobs.ended("1")).resolves.toMatchObject({ phase: "ended" });
  expect(ids(made.jobs)).toEqual(["1"]);
});

test("whoever waits is told of the end, and not before", async () => {
  const { jobs } = make();
  const told = vi.fn();
  jobs.receive(checking());
  const waiting = jobs.ended("1").then(told);

  jobs.receive(working(1));
  await Promise.resolve();
  expect(told).not.toHaveBeenCalled();
  jobs.receive(ended());
  await waiting;

  expect(told).toHaveBeenCalledWith(ended());
});

test("once the stream opens the current job and those awaited are read", async () => {
  const { jobs, requests } = make({
    readCurrentJob: async () => working(2, "3"),
    readJob: async (id) => ended(id),
  });
  jobs.receive(working(1, "1"));
  const waiting = jobs.ended("1");

  await jobs.connected();

  expect(requests.readJob).toHaveBeenCalledWith("1");
  expect(requests.readJob).toHaveBeenCalledTimes(1);
  await expect(waiting).resolves.toMatchObject({ id: "1", phase: "ended" });
  expect(ids(jobs)).toEqual(["1", "3"]);
});

test("a current job that has ended does not pass a later one", async () => {
  let answer = (_: JobReply | null) => {};
  const { jobs } = make({
    readCurrentJob: () => new Promise((resolve) => (answer = resolve)),
  });
  const reading = jobs.connected();

  jobs.receive(working(0, "2"));
  answer(ended("1"));
  await reading;

  expect(ids(jobs)).toEqual(["1", "2"]);
});

test("a job the server does not know any more is let go", async () => {
  const { jobs } = make();
  jobs.receive(working(1));
  const waiting = jobs.ended("1");
  const failed = expect(waiting).rejects.toThrow("not known any more");

  await jobs.connected();

  await failed;
  expect(ids(jobs)).toEqual([]);
});

test("a server that cannot be reached leaves what is known", async () => {
  const { jobs } = make({
    readCurrentJob: async () => {
      throw new Error("The app did not answer.");
    },
  });
  jobs.receive(working(1));

  await jobs.connected();

  expect(ids(jobs)).toEqual(["1"]);
});

const newBatch = (more: Partial<NewBatchJob>): NewBatchJob => ({
  id: "9",
  kind: "new_batch",
  path: null,
  name: null,
  phase: "ended",
  done: 0,
  total: 0,
  current: null,
  stopping: false,
  outcome: "done",
  error: null,
  report: null,
  ...more,
});

const carryOut = (job: NewBatchJob) => {
  const { jobs } = make({
    startJob: async () => newBatch({ phase: "checking", outcome: null }),
  });
  const done = jobs.carryOut<"new_batch">({
    change: { kind: "new_batch", devices: [], date: "2026-11", title: "" },
    fingerprint: "f",
  });
  // The news of the end comes after the answer.
  queueMicrotask(() => queueMicrotask(() => jobs.receive(job)));
  return done;
};

test("a change carried out gives its report", async () => {
  const report = { path: "2026/2026-11", new_batch: true, added: ["Camera"] };

  await expect(carryOut(newBatch({ report }))).resolves.toEqual(report);
});

test.each([
  ["refused", "InvalidName", true],
  ["failed", "FolderNotChanged", true],
  ["failed", "RuntimeError", false],
] as const)("a job %s with %s is thrown", async (outcome, kind, asNo) => {
  const error = { kind, message: "why", part: "title" as const };

  const thrown = await carryOut(newBatch({ outcome, error })).catch((e) => e);

  expect(thrown.message).toBe("why");
  expect(thrown instanceof Refused).toBe(asNo);
});

test("a job stopped before it began says that nothing changed", async () => {
  await expect(carryOut(newBatch({ outcome: "stopped" }))).rejects.toThrow(
    "nothing was changed",
  );
});
