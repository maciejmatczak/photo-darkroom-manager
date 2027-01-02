"""Text and JSON renderings of core values: views, previews, reports, settings."""

from __future__ import annotations

import dataclasses
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from enum import Enum
from pathlib import PurePath
from typing import Any

from photo_darkroom_manager.core import (
    Action,
    ArchivePreview,
    ArchiveReport,
    Counts,
    FolderView,
    NewBatchPreview,
    NewBatchReport,
    Outcome,
    PublishPreview,
    PublishReport,
    RenamePreview,
    RenameReport,
    TidyPreview,
    TidyReport,
)

Data = dict[str, object]

_LIST_LINES = 35


def ident(path: PurePath) -> str:
    """A darkroom path as an id: forward slashes, empty for the darkroom."""
    return path.as_posix() if path.parts else ""


def shown(path: PurePath) -> str:
    """A darkroom path as the user reads it; the darkroom has no name."""
    return ident(path) or "(darkroom)"


def plain(value: object) -> Any:
    """*value* as JSON data: paths as POSIX text, dataclasses as dicts."""
    if isinstance(value, PurePath):
        return ident(value)
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {
            f.name: plain(getattr(value, f.name)) for f in dataclasses.fields(value)
        }
    if isinstance(value, Mapping):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple | set | frozenset):
        return [plain(v) for v in value]
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def _capped(lines: Sequence[str]) -> list[str]:
    out = [f"  {line}" for line in lines[:_LIST_LINES]]
    if len(lines) > _LIST_LINES:
        out.append(f"  … and {len(lines) - _LIST_LINES} more")
    return out


def _list(title: str, lines: Sequence[str]) -> list[str]:
    return [f"{title}: {len(lines)}", *_capped(lines)] if lines else []


def _reasons(items: Sequence[Any], what: Callable[[Any], str]) -> list[str]:
    return [what(item) for item in items]


# ---------------------------------------------------------------------------
# Folder views
# ---------------------------------------------------------------------------


def _counts_data(counts: Counts | None) -> Data | None:
    if counts is None:
        return None
    return plain(counts)


def _counts_text(counts: Counts | None) -> str:
    if counts is None:
        return "not counted"
    parts = [
        _counted(counts.photos, "photo"),
        _counted(counts.videos, "video"),
        *([_counted(counts.sidecars, "sidecar")] if counts.sidecars else []),
        f"{counts.other} other",
    ]
    return f"{', '.join(parts)} ({_counted(counts.files, 'file')})"


def _counted(number: int, thing: str) -> str:
    return f"{number} {thing}" if number == 1 else f"{number} {thing}s"


def _media_text(number: int) -> str:
    """So many photos and videos, counted together."""
    return "1 photo or video" if number == 1 else f"{number} photos and videos"


def _untidy_text(view: FolderView, *, to_tidy_here: str, to_tidy_below: str) -> str:
    """What waits to be tidied in and below *view*; empty when nothing does."""
    here, total = view.untidy_here, view.untidy_total
    if here:
        with_below = f", {total} with those below" if total > here else ""
        return f"untidy: {_media_text(here)}{to_tidy_here}{with_below}"
    if total:
        return f"needs attention: {_media_text(total)}{to_tidy_below}"
    return ""


def _never_read(view: FolderView) -> bool:
    """Whether nothing is known of what is in *view*."""
    return view.problem is not None and view.here is None


def _not_known(view: FolderView) -> list[str]:
    """What keeps *view*'s numbers from being certain, a line for each folder."""
    return [f"{shown(u.path)} cannot be read: {u.reason}" for u in view.unread]


def view_data(
    view: FolderView, actions: Callable[[FolderView], frozenset[Action]], depth: int
) -> Data:
    """A view with children down to *depth*; deeper levels only counted. What
    is not known is null, and then the view says why."""
    data: Data = {
        "id": ident(view.path),
        "name": view.name,
        "kind": view.kind.value,
        "files": _counts_data(view.here),
        "total": _counts_data(view.total),
        "untidy_here": view.untidy_here,
        "untidy_total": view.untidy_total,
        "actions": sorted(actions(view)),
        "child_count": view.child_count,
    }
    if _never_read(view):
        data.update(untidy_here=None, untidy_total=None, child_count=None)
    if view.problem:
        data["problem"] = view.problem
    if view.unread:
        data["unread"] = [
            {"id": ident(u.path), "reason": u.reason} for u in view.unread
        ]
    if depth > 0:
        data["children"] = [view_data(c, actions, depth - 1) for c in view.children]
    return data


def view_text(
    view: FolderView, actions: Callable[[FolderView], frozenset[Action]], depth: int
) -> str:
    if _never_read(view):
        counts = [f"  files here: ?  (cannot be read: {view.problem})"]
        counts += ["  files total: ?"]
    else:
        counts = [
            f"  files here: {_counts_text(view.here)}",
            f"  files total: {_counts_text(view.total)}",
            *_list("  not all known", _not_known(view)),
        ]
    lines = [f"{shown(view.path)}  [{view.kind.value}]", *counts]
    untidy = _untidy_text(
        view, to_tidy_here=" to tidy directly here", to_tidy_below=" to tidy below"
    )
    if untidy:
        lines.append(f"  {untidy}")
    lines.append(f"  actions: {', '.join(sorted(actions(view)))}")
    if view.children:
        lines.append("  children:")
        for child in view.children:
            _tree_lines(child, depth - 1, 2, lines)
    return "\n".join(lines)


def _tree_lines(view: FolderView, depth: int, indent: int, out: list[str]) -> None:
    pad = "  " * indent
    untidy = _untidy_text(view, to_tidy_here="", to_tidy_below=" below")
    mark = f"  {untidy}" if untidy else ""
    if _never_read(view):
        counts = f"?  (cannot be read: {view.problem})"
    else:
        counts = _counts_text(view.total)
        if view.unread:
            counts += f"  (not all known: {'; '.join(_not_known(view))})"
    out.append(f"{pad}{view.name}  [{view.kind.value}]  {counts}{mark}")
    if not view.child_count:
        return
    if depth > 0:
        for child in view.children:
            _tree_lines(child, depth - 1, indent + 1, out)
    else:
        out.append(f"{pad}  … {view.child_count} more below")


# ---------------------------------------------------------------------------
# Previews
# ---------------------------------------------------------------------------

Preview = (
    TidyPreview | PublishPreview | ArchivePreview | RenamePreview | NewBatchPreview
)
Report = TidyReport | PublishReport | ArchiveReport | RenameReport | NewBatchReport


def _tidy_clashes(p: TidyPreview) -> list[str]:
    """Each photo or video that stays: its files, then what is taken."""
    if not p.clashes:
        return []
    lines: list[str] = []
    for clash in p.clashes:
        first, *others = [file.name for file in clash.files]
        folder = clash.files[0].parent.as_posix()
        with_it = f" with {', '.join(others)}" if others else ""
        lines.append(f"{clash.kind.value} in {folder}: {first}{with_it}")
        lines += [
            f"  {t.file.name} → {t.target.as_posix()} "
            f"({t.reason}: {t.taken_by.as_posix()})"
            for t in clash.taken
        ]
    return [f"Clashes: {len(p.clashes)}", *_capped(lines)]


def _tidy_text(p: TidyPreview) -> list[str]:
    if not (p.photos or p.videos or p.clashes):
        head = [f"Nothing to tidy in {shown(p.path)}"]
    else:
        moving = (
            f"{_counted(p.photos, 'photo')}, {_counted(p.videos, 'video')} "
            f"({_counted(p.files, 'file')})"
        )
        clashes = len(p.clashes)
        held = f", {clashes} clash{'es' if clashes > 1 else ''}" if clashes else ""
        head = [f"Tidy {shown(p.path)}: {moving}{held}"]
    return [
        *head,
        *_tidy_clashes(p),
        *_left_alone(p),
    ]


def _file_clashes(p: PublishPreview | ArchivePreview) -> list[str]:
    return _list(
        "Clashes",
        _reasons(p.clashes, lambda c: f"{c.file.as_posix()} (taken by {c.taken_by})"),
    )


def _devices(p: PublishPreview | ArchivePreview) -> list[str]:
    """The devices it is about, when they are more than the path names."""
    return [f"Devices: {', '.join(p.devices)}"] if len(p.devices) > 1 else []


def _project_folders(p: ArchivePreview) -> list[str]:
    if not p.project_folders:
        return []
    return [f"Project folders: {', '.join(p.project_folders)}"]


def _stays(names: Sequence[str], one: str, many: str) -> list[str]:
    """What stays in the darkroom of a batch, in the window's words."""
    if not names:
        return []
    *first, last = names
    both = f"{', '.join(first)} and {last}" if first else last
    return [f"{both} {many if first else one} in the darkroom"]


def _left_alone(p: TidyPreview | PublishPreview | ArchivePreview) -> list[str]:
    return _list(
        "Left alone",
        _reasons(p.left_alone, lambda a: f"{a.file.as_posix()} ({a.reason})"),
    )


def _publish_text(p: PublishPreview) -> list[str]:
    if not (p.new or p.already_there or p.clashes):
        head = [f"Nothing to publish from {shown(p.path)}"]
    else:
        head = [
            f"Publish {shown(p.path)}: {p.new} new, {p.already_there} already "
            f"there, {len(p.clashes)} clashes",
            f"To:   {p.showroom_path}",
            *_devices(p),
        ]
    if p.shared_with:
        head.append(f"The album is shared with {', '.join(p.shared_with)}")
    return [
        *head,
        *_file_clashes(p),
        *_left_alone(p),
    ]


def _archive_held_back(p: ArchivePreview) -> list[str]:
    return [
        *_file_clashes(p),
        *_list(
            "Blocked",
            _reasons(
                p.blockers,
                lambda b: f"{b.archive_file} keeps {b.holds_back} file(s) out",
            ),
        ),
    ]


def _archive_text(p: ArchivePreview) -> list[str]:
    if not (p.files or p.already_there or p.clashes or p.blockers):
        head = [f"Nothing to archive in {shown(p.path)}"]
    else:
        head = [
            f"Archive {shown(p.path)}: {p.files} files, {p.already_there} already "
            f"there, {len(p.clashes)} clashes, {len(p.blockers)} blocked",
            f"To:   {p.archive_path}",
            *_devices(p),
            *_project_folders(p),
        ]
    if p.from_publish:
        head.append(
            f"In PUBLISH: {_counted(p.from_publish, 'file')}; they go to the "
            "archive, not to the showroom"
        )
    if p.files or p.already_there:
        head += _stays(p.staying, "stays", "stay")
    return [
        *head,
        *_archive_held_back(p),
        *_left_alone(p),
    ]


def _rename_text(p: RenamePreview) -> list[str]:
    if p.unchanged:
        return [f"No change: {p.path.name}"]
    return [
        f"Rename {p.path.name} to {p.new_path.name}",
        f"In: {shown(p.path.parent)}",
        *([f"Devices: {', '.join(p.devices)}"] if p.devices else []),
    ]


def _new_batch_text(p: NewBatchPreview) -> list[str]:
    if p.unchanged:
        return [f"No change: {shown(p.path)} has {', '.join(p.devices)}"]
    lines = [
        f"Create batch {shown(p.path)}"
        if p.new_batch
        else f"Add to batch {shown(p.path)}",
        f"Devices: {', '.join(p.adds)}",
    ]
    if p.joins_settings:
        lines.append(f"Added to your devices: {', '.join(p.joins_settings)}")
    elif p.new_devices:
        lines.append(f"Not in any batch yet: {', '.join(p.new_devices)}")
    return lines


_PREVIEW_TEXT: dict[type, Callable[[Any], list[str]]] = {
    TidyPreview: _tidy_text,
    PublishPreview: _publish_text,
    ArchivePreview: _archive_text,
    RenamePreview: _rename_text,
    NewBatchPreview: _new_batch_text,
}


def preview_text(preview: Preview, confirm: str | None) -> str:
    """A preview in its own terms, its fingerprint and how to run it."""
    lines = _PREVIEW_TEXT[type(preview)](preview)
    lines += ["", f"plan {preview.fingerprint}"]
    if confirm is not None:
        lines.append(f"run it: {confirm}")
    return "\n".join(lines)


_HELD_BACK_TEXT: dict[type, Callable[[Any], list[str]]] = {
    TidyPreview: _tidy_clashes,
    PublishPreview: _file_clashes,
    ArchivePreview: _archive_held_back,
}


def held_back_text(preview: Preview) -> list[str]:
    """The files that would stop a run: clashes, and what blocks an archive."""
    return _HELD_BACK_TEXT[type(preview)](preview)


def preview_data(
    action: str,
    preview: Preview,
    confirm: Sequence[str] | None,
    *,
    no_title: bool = False,
) -> Data:
    """A preview's own fields, with its action and how to run it.

    A rename's ``change`` also says as ``drop_title`` whether ``--no-title``
    asked for it, which the core takes as a blank title.
    """
    fields: Data = plain(preview)
    if isinstance(preview, RenamePreview):
        change: Data = plain(preview.change)
        if no_title:
            change["title"] = None
        fields["change"] = {**change, "drop_title": no_title}
    return {
        "kind": "plan",
        "action": action,
        "id": ident(preview.path),
        **fields,
        "confirm": list(confirm) if confirm is not None else None,
    }


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------


def stopped_words(report: object) -> str | None:
    """Why a run did not reach every file; ``None`` when nobody stopped it."""
    stopped = getattr(report, "outcome", None) is Outcome.STOPPED
    return "you stopped it" if stopped else None


def _problems(report: Any, skipped: str | None = None) -> list[str]:
    lines: list[str] = []
    failed = getattr(report, "failed", ())
    if failed:
        lines.append(f"failed: {len(failed)} file(s)")
        lines += _capped([f"{f.file.as_posix()}: {f.reason}" for f in failed])
    if getattr(report, "skipped", 0):
        lines.append(f"skipped: {skipped or f'{report.skipped} clash(es)'}")
    if getattr(report, "not_reached", 0):
        lines.append(f"not reached: {report.not_reached} file(s)")
    if stopped := stopped_words(report):
        lines.append(f"stopped: {stopped}")
    if getattr(report, "log", None):
        lines.append(f"log: {report.log}")
    return lines


def _tidy_report(r: TidyReport) -> list[str]:
    return [
        f"Tidied {shown(r.path)}: {_counted(r.photos_moved, 'photo')}, "
        f"{_counted(r.videos_moved, 'video')} moved "
        f"({_counted(r.files_moved, 'file')})",
        *_problems(r, f"{_media_text(r.skipped)} with a clash"),
    ]


def _publish_report(r: PublishReport) -> list[str]:
    return [
        f"Published {shown(r.path)}: {r.published} files, {r.replaced} replaced",
        *_problems(r),
    ]


def _archive_report(r: ArchiveReport) -> list[str]:
    lines = [
        f"Archived {shown(r.path)}: {r.archived} files",
        *_stays(r.staying, "stayed", "stayed"),
        *_problems(r),
    ]
    if r.kept_folders:
        lines.append(f"kept folders: {len(r.kept_folders)}")
        lines += _capped([str(p) for p in r.kept_folders])
    return lines


def _rename_report(r: RenameReport) -> list[str]:
    if r.path == r.new_path:
        return [f"No change: {r.path.name}"]
    return [f"Renamed {r.path.name} to {r.new_path.name}"]


def _new_batch_report(r: NewBatchReport) -> list[str]:
    if not r.added:
        return [f"No change: {shown(r.path)}"]
    did = "Created batch" if r.new_batch else "Added to batch"
    return [f"{did} {shown(r.path)}: {', '.join(r.added)}"]


_REPORT_TEXT: dict[type, Callable[[Any], list[str]]] = {
    TidyReport: _tidy_report,
    PublishReport: _publish_report,
    ArchiveReport: _archive_report,
    RenameReport: _rename_report,
    NewBatchReport: _new_batch_report,
}


def report_text(outcome: str, report: Report) -> str:
    """The outcome, then what the report says in its own terms."""
    first, *rest = _REPORT_TEXT[type(report)](report)
    return "\n".join([f"{outcome}: {first}", *rest])


def report_data(action: str, outcome: str, report: Report) -> Data:
    """A report's own fields, with its action and outcome; how the core says a
    run ended is given as why it ``stopped``."""
    fields: Data = {}
    for key, value in plain(report).items():
        if key == "outcome":
            key, value = "stopped", stopped_words(report)
        fields[key] = value
    return {"kind": "result", "action": action, "outcome": outcome, **fields}


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------


def value_text(value: object) -> str:
    return "" if value is None else str(value)


def value_data(value: object) -> object:
    if value is None or isinstance(value, bool | int | float | str):
        return value
    return str(value)


def problems_data(problems: Mapping[str, str]) -> list[Data]:
    return [{"key": k, "message": m} for k, m in problems.items()]


def problems_text(problems: Mapping[str, str]) -> list[str]:
    return [f"  {k}: {m}" for k, m in problems.items()]
