// Made-up runs and previews: for the tests and the page of building blocks.

import type { RunReply, TidyPreview, TidyReport } from "$server/types";

export const WALK = "Camera/2026/2026-10 Walk";

export const sampleReport = (
  more: Partial<TidyReport> = {},
): TidyReport => ({
  path: WALK,
  photos_moved: 12,
  videos_moved: 0,
  files_moved: 31,
  failed: [],
  skipped: 0,
  not_reached: 0,
  stopped: null,
  left_alone: [],
  log: null,
  changed: [WALK],
  ...more,
});

export const sampleRun = (more: Partial<RunReply> = {}): RunReply => ({
  id: "1",
  action: "tidy",
  path: WALK,
  name: "2026-10 Walk",
  phase: "running",
  done: 0,
  total: 31,
  current: null,
  stopping: false,
  report: null,
  error: null,
  ...more,
});

export const samplePreview = (
  more: Partial<TidyPreview> = {},
): TidyPreview => ({
  path: WALK,
  photos: 12,
  videos: 0,
  files: 31,
  clashes: [],
  left_alone: [],
  fingerprint: "abc",
  needs_confirmation: true,
  ...more,
});
