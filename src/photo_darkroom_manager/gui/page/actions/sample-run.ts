// Made-up runs and previews: for the tests and the page of building blocks.

import type {
  ArchivePreview,
  ArchiveReport,
  ArchiveRunReply,
  PublishPreview,
  PublishReport,
  PublishRunReply,
  TidyPreview,
  TidyReport,
  TidyRunReply,
} from "$server/types";

export const WALK = "2026/2026-10 Walk/Camera";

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
  outcome: "done",
  left_alone: [],
  log: null,
  changed: [WALK],
  ...more,
});

const followed = {
  id: "1",
  path: WALK,
  name: "2026-10 Walk",
  phase: "running",
  done: 0,
  total: 31,
  current: null,
  stopping: false,
  error: null,
} as const;

export const sampleRun = (more: Partial<TidyRunReply> = {}): TidyRunReply => ({
  ...followed,
  action: "tidy",
  report: null,
  ...more,
});

export const samplePublishRun = (
  report: Partial<PublishReport> = {},
  more: Partial<PublishRunReply> = {},
): PublishRunReply => ({
  ...followed,
  action: "publish",
  phase: "finished",
  report: {
    path: WALK,
    showroom_path: "S:/2026/2026-10 Walk",
    published: 8,
    replaced: 0,
    failed: [],
    skipped: 0,
    not_reached: 0,
    outcome: "done",
    left_alone: [],
    log: null,
    changed: [WALK],
    ...report,
  },
  ...more,
});

export const sampleArchiveRun = (
  report: Partial<ArchiveReport> = {},
  more: Partial<ArchiveRunReply> = {},
): ArchiveRunReply => ({
  ...followed,
  action: "archive",
  phase: "finished",
  report: {
    path: WALK,
    archive_path: "A:/2026/2026-10 Walk/Camera",
    archived: 150,
    failed: [],
    skipped: 0,
    not_reached: 0,
    outcome: "done",
    left_alone: [],
    kept_folders: [],
    log: null,
    changed: ["2026/2026-10 Walk"],
    ...report,
  },
  ...more,
});

export const samplePublishPreview = (
  more: Partial<PublishPreview> = {},
): PublishPreview => ({
  path: WALK,
  devices: ["Camera"],
  showroom_path: "S:/2026/2026-10 Walk",
  new: 8,
  already_there: 0,
  clashes: [],
  left_alone: [],
  fingerprint: "abc",
  needs_confirmation: true,
  ...more,
});

export const sampleClash = (name = "IMG_1.jpg") => ({
  folder: WALK,
  file: `${WALK}/PUBLISH/${name}`,
  name,
  taken_by: `S:/2026/2026-10 Walk/${name}`,
  ours: { size: 7_130_317, modified: "2026-10-18T19:14:00Z" },
  theirs: { size: 4_299_162, modified: "2026-10-13T07:02:00Z" },
});

export const sampleArchivePreview = (
  more: Partial<ArchivePreview> = {},
): ArchivePreview => ({
  path: WALK,
  devices: ["Camera"],
  project_folders: [],
  archive_path: "A:/2026/2026-10 Walk/Camera",
  files: 150,
  already_there: 0,
  clashes: [],
  blockers: [],
  left_alone: [],
  from_publish: 0,
  fingerprint: "abc",
  needs_confirmation: true,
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
