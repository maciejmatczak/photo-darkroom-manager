// Generated from the server's API by `npm run types`; do not edit.

/**
 * What a user can do to a folder, if its kind allows it.
 */
export type Action = "open" | "new_batch" | "rename" | "tidy" | "cull" | "edit" | "publish" | "archive";
/**
 * What a folder is in the darkroom's layout; ``darkroom`` recognises it.
 */
export type FolderKind = "darkroom" | "device" | "year" | "batch" | "publish" | "bucket" | "subfolder" | "unrecognised";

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
export interface RefusalReply {
  kind: string;
  message: string;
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
