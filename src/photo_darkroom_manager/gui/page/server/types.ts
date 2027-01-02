// Generated from the server's API by `npm run types`; do not edit.

/**
 * What a user can do to a folder, if its kind allows it.
 */
export type Action = "open" | "new_batch" | "rename" | "add_device" | "tidy" | "cull" | "edit" | "publish" | "archive";
/**
 * How far a job is; the order is the order it goes through.
 */
export type Phase = "checking" | "working" | "ended";
/**
 * How a job ended. A report's ``Outcome`` is one of the first three.
 */
export type JobOutcome = "done" | "stopped" | "failed" | "refused";
/**
 * How a run that moves files ended.
 */
export type Outcome = "done" | "stopped" | "failed";
export type ChangeRequest =
  TidyChange | PublishChange | ArchiveChange | RenameChange | NewBatchChange | AddDevicesChange;
export type EventMessage = JobEvent | DarkroomEvent | SettingsEvent | ClosingEvent;
export type JobReply = TidyJob | PublishJob | ArchiveJob | RenameJob | NewBatchJob | AddDevicesJob;
/**
 * What a folder is in the darkroom's layout; ``darkroom`` recognises it.
 */
export type FolderKind =
  "darkroom" | "year" | "batch" | "device" | "project" | "publish" | "bucket" | "subfolder" | "unrecognised";
export type MediaKind = "photo" | "video";
/**
 * The user's answer to clashes; which a change allows, the change says.
 */
export type OnClash = "stop" | "skip" | "replace";
/**
 * What to open of a folder of the darkroom.
 */
export type OpenWhat = "folder" | "cull" | "edit" | "album" | "archive_folder" | "file_to_publish" | "file_in_album";
export type PreviewReply =
  | TidyPreviewReply
  | PublishPreviewReply
  | ArchivePreviewReply
  | RenamePreviewReply
  | NewBatchPreviewReply
  | AddDevicesPreviewReply;

export interface AddDevicesChange {
  kind: "add_devices";
  path: string;
  devices: string[];
}
export interface AddDevicesJob {
  id: string;
  phase: Phase;
  done: number;
  total: number;
  current: string | null;
  stopping: boolean;
  outcome: JobOutcome | null;
  error: ErrorReply | null;
  kind: "add_devices";
  path: string;
  name: string;
  report: NewBatchReportData | null;
}
export interface ErrorReply {
  kind: string;
  message: string;
  part: "device" | "date" | "title" | null;
}
export interface NewBatchReportData {
  path: string;
  new_batch: boolean;
  added: string[];
}
export interface AddDevicesPreviewReply {
  kind: "add_devices";
  preview: NewBatchPreviewData;
}
export interface NewBatchPreviewData {
  path: string;
  new_batch: boolean;
  devices: string[];
  adds: string[];
  new_devices: string[];
  joins_settings: string[];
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
export interface ArchiveChange {
  kind: "archive";
  path: string;
}
export interface ArchiveClash {
  file: string;
  taken_by: string;
}
export interface ArchiveJob {
  id: string;
  phase: Phase;
  done: number;
  total: number;
  current: string | null;
  stopping: boolean;
  outcome: JobOutcome | null;
  error: ErrorReply | null;
  kind: "archive";
  path: string;
  name: string;
  report: ArchiveReport | null;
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
export interface LeftAlone {
  file: string;
  reason: string;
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
export interface ArchivePreviewReply {
  kind: "archive";
  preview: ArchivePreview;
}
export interface AreaFolder {
  there: boolean | null;
  problem: string | null;
}
export interface AreaLook {
  problem: string | null;
  warning: string | null;
}
export interface TidyChange {
  kind: "tidy";
  path: string;
}
export interface PublishChange {
  kind: "publish";
  path: string;
}
export interface RenameChange {
  kind: "rename";
  path: string;
  date: string | null;
  title: string | null;
}
export interface NewBatchChange {
  kind: "new_batch";
  devices: string[];
  date: string;
  title: string;
}
export interface ChooseFolderRequest {
  text: string;
}
export interface ChosenFolderReply {
  path: string | null;
}
export interface CloseRequest {
  answer: "keep" | "stop";
}
export interface ClosingEvent {
  changed: "closing";
  closing: "no" | "asking" | "stopping";
}
export interface ClosingReply {
  closing: "no" | "asking" | "stopping";
}
export interface Counts {
  photos: number;
  videos: number;
  sidecars: number;
  other: number;
  files: number;
}
export interface DarkroomEvent {
  changed: "darkroom";
}
export interface JobEvent {
  changed: "job";
  job: JobReply;
}
export interface TidyJob {
  id: string;
  phase: Phase;
  done: number;
  total: number;
  current: string | null;
  stopping: boolean;
  outcome: JobOutcome | null;
  error: ErrorReply | null;
  kind: "tidy";
  path: string;
  name: string;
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
export interface PublishJob {
  id: string;
  phase: Phase;
  done: number;
  total: number;
  current: string | null;
  stopping: boolean;
  outcome: JobOutcome | null;
  error: ErrorReply | null;
  kind: "publish";
  path: string;
  name: string;
  report: PublishReport | null;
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
export interface RenameJob {
  id: string;
  phase: Phase;
  done: number;
  total: number;
  current: string | null;
  stopping: boolean;
  outcome: JobOutcome | null;
  error: ErrorReply | null;
  kind: "rename";
  path: string;
  name: string;
  report: RenameReportData | null;
}
export interface RenameReportData {
  path: string;
  new_path: string;
}
export interface NewBatchJob {
  id: string;
  phase: Phase;
  done: number;
  total: number;
  current: string | null;
  stopping: boolean;
  outcome: JobOutcome | null;
  error: ErrorReply | null;
  kind: "new_batch";
  path: string | null;
  name: string | null;
  report: NewBatchReportData | null;
}
export interface SettingsEvent {
  changed: "settings";
}
export interface FolderReply {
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
  child_count: number;
  album: AreaFolder | null;
  archive_folder: AreaFolder | null;
  problem: string | null;
  unread: Unread[];
  children: FolderWithActions[];
  batch: FolderWithActions | null;
  name: string;
  title: string;
  actions: Action[];
}
export interface Unread {
  path: string;
  reason: string;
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
export interface NewBatchPreviewReply {
  kind: "new_batch";
  preview: NewBatchPreviewData;
}
export interface OpenRequest {
  path: string;
  what: OpenWhat;
  name: string | null;
}
export interface TidyPreviewReply {
  kind: "tidy";
  preview: TidyPreview;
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
export interface TidyClash {
  kind: MediaKind;
  files: string[];
  taken: TakenTarget[];
}
export interface TakenTarget {
  file: string;
  target: string;
  taken_by: string;
  reason: string;
}
export interface PublishPreviewReply {
  kind: "publish";
  preview: PublishPreview;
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
export interface RenamePreviewReply {
  kind: "rename";
  preview: RenamePreviewData;
}
export interface RenamePreviewData {
  path: string;
  new_path: string;
  devices: string[];
  date: string;
  title: string | null;
  unchanged: boolean;
  fingerprint: string;
}
export interface RefreshRequest {
  path: string;
}
export interface RunGoingOnReply {
  action: string;
  since: string;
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
  setup: SetupState;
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
export interface StartJobRequest {
  change: ChangeRequest;
  fingerprint: string;
  on_clash: OnClash;
}
export interface TreeReply {
  tree: FolderWithActions | null;
  reading: boolean;
  problem: string | null;
  version: number;
  devices: string[];
  found: number;
  hidden: number;
}
