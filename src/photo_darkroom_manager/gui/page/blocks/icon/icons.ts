// The icons the tree repeats on every row, by the name its rows ask with.

import {
  Archive,
  BrushCleaning,
  Calendar,
  Camera,
  ChevronRight,
  File,
  Folder,
  FolderCog,
  Image,
  Images,
  Pencil,
  Plus,
  SlidersHorizontal,
  Star,
  TriangleAlert,
  Upload,
  Video,
} from "@lucide/svelte";

export const ICONS = {
  archive: Archive,
  batch: Images,
  cull: Star,
  device: Camera,
  edit: SlidersHorizontal,
  file: File,
  folder: Folder,
  new: Plus,
  odd: TriangleAlert,
  open: ChevronRight,
  photo: Image,
  project: FolderCog,
  rename: Pencil,
  tidy: BrushCleaning,
  upload: Upload,
  video: Video,
  year: Calendar,
};

export type IconName = keyof typeof ICONS;
