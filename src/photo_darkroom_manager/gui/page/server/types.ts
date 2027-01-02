// Generated from the server's API by `npm run types`; do not edit.

/**
 * What a user can do to a folder, if its kind allows it.
 */
export type Action = "open" | "new_batch" | "rename" | "add_device" | "tidy" | "cull" | "edit" | "publish" | "archive";
/**
 * How a run that moves files ended.
 */
export type Outcome = "done" | "stopped" | "failed";
/**
 * The user's answer to clashes when nothing may be replaced.
 */
export type StopOrSkip = "stop" | "skip";
/**
 * What a folder is in the darkroom's layout; ``darkroom`` recognises it.
 */
export type FolderKind =
  "darkroom" | "year" | "batch" | "device" | "project" | "publish" | "bucket" | "subfolder" | "unrecognised";
export type MediaKind = "photo" | "video";
/**
 * The user's answer to clashes when replacing is allowed (publish).
 */
export type StopSkipOrReplace = "stop" | "skip" | "replace";

export interface AddDevicesRequest {
  path: string;
  devices: string[];
}
export interface AddDevicesRunRequest {
  path: string;
  devices: string[];
  fingerprint: string;
}
export interface AppFailedReply {
  message: string;
  detail: string | null;
  program: string | null;
  exit_code: number | null;
}
export interface ArchiveBlocker {
  archive_file: string;
  holds_back: number;
}
export interface ArchiveClash {
  file: string;
  taken_by: string;
}
export interface ArchivePreview {
  path: string;
  devices: string[];
  project_folders: string[];
  archive_path: string;
  files: number;
  already_there: number;
  clashes: ArchiveClash[];
  blockers: ArchiveBlocker[];
  left_alone: LeftAlone[];
  from_publish: number;
  fingerprint: string;
  needs_confirmation: boolean;
}
export interface LeftAlone {
  file: string;
  reason: string;
}
export interface ArchiveReport {
  path: string;
  archive_path: string;
  archived: number;
  failed: Failure[];
  skipped: number;
  not_reached: number;
  outcome: Outcome;
  left_alone: LeftAlone[];
  kept_folders: string[];
  log: string | null;
  changed: string[];
}
export interface Failure {
  file: string;
  reason: string;
}
export interface ArchiveRunReply {
  id: string;
  path: string;
  name: string;
  phase: "running" | "finished" | "failed";
  done: number;
  total: number;
  current: string | null;
  stopping: boolean;
  error: string | null;
  action: "archive";
  report: ArchiveReport | null;
}
export interface ArchiveStartRequest {
  path: string;
  fingerprint: string;
  choice: StopOrSkip;
}
export interface AreaFolder {
  there: boolean | null;
  problem: string | null;
}
export interface AreaLook {
  problem: string | null;
  warning: string | null;
}
export interface BatchWhereabouts {
  path: string;
  album: AreaFolder;
  archive_folder: AreaFolder;
  devices: DeviceWhereabouts[];
}
export interface DeviceWhereabouts {
  path: string;
  archive_folder: AreaFolder;
}
export interface ChooseFolderRequest {
  text: string;
}
export interface ChosenFolderReply {
  path: string | null;
}
export interface ClashFileRequest {
  path: string;
  name: string;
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
  to_publish: number;
  children: FolderWithActions[];
  name: string;
  title: string;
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
export interface KnownDevices {
  names: string[];
  main: string | null;
}
export interface LookRequest {
  area: "showroom" | "archive";
  texts: SettingTexts;
}
export interface SettingTexts {
  darkroom: string;
  showroom: string;
  archive: string;
  cull_command: string;
  edit_command: string;
  transfer: string;
  devices: string;
}
export interface NewBatchCreateRequest {
  devices: string[];
  date: string;
  title: string;
  fingerprint: string;
}
export interface NewBatchPreviewReply {
  path: string;
  new_batch: boolean;
  devices: string[];
  adds: string[];
  new_devices: string[];
  joins_settings: string[];
  fingerprint: string;
}
export interface NewBatchReply {
  path: string;
  new_batch: boolean;
  added: string[];
}
export interface NewBatchRequest {
  devices: string[];
  date: string;
  title: string;
}
export interface PublishClash {
  file: string;
  folder: string;
  name: string;
  taken_by: string;
  ours: SizeAndDate;
  theirs: SizeAndDate;
}
export interface SizeAndDate {
  size: number;
  modified: string;
}
export interface PublishPreview {
  path: string;
  devices: string[];
  showroom_path: string;
  new: number;
  already_there: number;
  clashes: PublishClash[];
  left_alone: LeftAlone[];
  fingerprint: string;
  needs_confirmation: boolean;
}
export interface PublishReport {
  path: string;
  showroom_path: string;
  published: number;
  replaced: number;
  failed: Failure[];
  skipped: number;
  not_reached: number;
  outcome: Outcome;
  left_alone: LeftAlone[];
  log: string | null;
  changed: string[];
}
export interface PublishRunReply {
  id: string;
  path: string;
  name: string;
  phase: "running" | "finished" | "failed";
  done: number;
  total: number;
  current: string | null;
  stopping: boolean;
  error: string | null;
  action: "publish";
  report: PublishReport | null;
}
export interface PublishStartRequest {
  path: string;
  fingerprint: string;
  choice: StopSkipOrReplace;
}
export interface RefusalReply {
  kind: string;
  message: string;
  part: "device" | "date" | "title" | null;
}
export interface RenamePreviewReply {
  path: string;
  new_path: string;
  devices: string[];
  date: string;
  title: string | null;
  unchanged: boolean;
  fingerprint: string;
}
export interface RenameReply {
  path: string;
  new_path: string;
}
export interface RenameRequest {
  path: string;
  date: string | null;
  title: string | null;
}
export interface RenameRunRequest {
  path: string;
  date: string | null;
  title: string | null;
  fingerprint: string;
}
export interface RunGoingOnReply {
  action: string;
  since: string;
}
export interface RunRequest {
  id: string;
}
export interface RunState {
  run: TidyRunReply | PublishRunReply | ArchiveRunReply | null;
  closing: "no" | "asking" | "stopping";
}
export interface TidyRunReply {
  id: string;
  path: string;
  name: string;
  phase: "running" | "finished" | "failed";
  done: number;
  total: number;
  current: string | null;
  stopping: boolean;
  error: string | null;
  action: "tidy";
  report: TidyReport | null;
}
export interface TidyReport {
  path: string;
  photos_moved: number;
  videos_moved: number;
  files_moved: number;
  failed: Failure[];
  skipped: number;
  not_reached: number;
  outcome: Outcome;
  left_alone: LeftAlone[];
  log: string | null;
  changed: string[];
}
export interface SaveSettingsReply {
  saved: boolean;
  problems: {
    [k: string]: string;
  };
  warnings: {
    [k: string]: string;
  };
  darkroom_changed: boolean;
  kept_copy: string | null;
}
export interface SettingsFormReply {
  texts: SettingTexts;
  checked: TextsChecked;
  stored: boolean;
  file: string;
  unreadable: string | null;
  can_choose_folder: boolean;
}
export interface TextsChecked {
  problems: {
    [k: string]: string;
  };
  warnings: {
    [k: string]: string;
  };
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
