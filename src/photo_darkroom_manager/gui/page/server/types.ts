// Generated from the server's API by `npm run types`; do not edit.

/**
 * What a user can do to a folder, if its kind allows it.
 */
export type Action = "open" | "new_batch" | "rename" | "tidy" | "cull" | "edit" | "publish" | "archive";
/**
 * What a folder is in the darkroom's layout; ``darkroom`` recognises it.
 */
export type FolderKind = "darkroom" | "device" | "year" | "batch" | "publish" | "bucket" | "subfolder" | "unrecognised";
export type MediaKind = "photo" | "video";
/**
 * The user's answer to clashes when nothing may be replaced.
 */
export type StopOrSkip = "stop" | "skip";

export interface AppFailedReply {
  message: string;
  detail: string | null;
  program: string | null;
  exit_code: number | null;
}
export interface AreaFolder {
  there: boolean | null;
  problem: string | null;
}
export interface BatchWhereabouts {
  path: string;
  album: AreaFolder;
  archive_folder: AreaFolder;
  album_shared_with: string[];
}
export interface CloseRequest {
  answer: "keep" | "stop";
}
export interface Counts {
  photos: number;
  videos: number;
  sidecars: number;
  other: number;
  files: number;
}
export interface Failure {
  file: string;
  reason: string;
}
export interface FolderReply {
  path: string;
}
export interface FolderRequest {
  path: string;
}
export interface FolderWithActions {
  path: string;
  kind: FolderKind;
  here: Counts | null;
  total: Counts | null;
  untidy_here: number;
  untidy_total: number;
  children: FolderWithActions[];
  name: string;
  actions: Action[];
}
export interface HTTPValidationError {
  detail: ValidationError[];
}
export interface ValidationError {
  loc: (string | number)[];
  msg: string;
  type: string;
  input: unknown;
  ctx: {
    [k: string]: unknown;
  };
}
export interface LeftAlone {
  file: string;
  reason: string;
}
export interface RefusalReply {
  kind: string;
  message: string;
}
export interface RunGoingOnReply {
  action: string;
  since: string;
}
export interface RunReply {
  id: string;
  action: "tidy";
  path: string;
  name: string;
  phase: "running" | "finished" | "failed";
  done: number;
  total: number;
  current: string | null;
  stopping: boolean;
  report: TidyReport | null;
  error: string | null;
}
export interface TidyReport {
  path: string;
  photos_moved: number;
  videos_moved: number;
  files_moved: number;
  failed: Failure[];
  skipped: number;
  not_reached: number;
  stopped: string | null;
  left_alone: LeftAlone[];
  log: string | null;
  changed: string[];
}
export interface RunRequest {
  id: string;
}
export interface RunState {
  run: RunReply | null;
  closing: "no" | "asking" | "stopping";
}
export interface SetupState {
  ready: boolean;
  problems: {
    [k: string]: string;
  };
  warnings: {
    [k: string]: string;
  };
}
export interface TakenTarget {
  file: string;
  target: string;
  taken_by: string;
  reason: string;
}
export interface TidyClash {
  kind: MediaKind;
  files: string[];
  taken: TakenTarget[];
}
export interface TidyPreview {
  path: string;
  photos: number;
  videos: number;
  files: number;
  clashes: TidyClash[];
  left_alone: LeftAlone[];
  fingerprint: string;
  needs_confirmation: boolean;
}
export interface TidyStartRequest {
  path: string;
  fingerprint: string;
  choice: StopOrSkip;
}
