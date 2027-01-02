"""The ``darkroom`` command line: parser, dispatch, output and exit codes.

Every command parses its input, calls the core through its front door and
renders what comes back; no domain rule is decided here. A command that
changes files is two calls: ``prepare`` shows the preview and, when the
preview says to ask (``needs_confirmation``), stops there unless the user
said yes in advance (``--yes``) or agreed to a fingerprint from an earlier
process (``--confirm``); then ``run`` does it, in this process.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable, Sequence
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, TextIO

import structlog

from photo_darkroom_manager.cli import _render
from photo_darkroom_manager.cli._targets import (
    ID_PREFIX,
    AmbiguousTargetError,
    OutsideDarkroomError,
    default_target,
    resolve,
)
from photo_darkroom_manager.cli._watch import ConsoleWatch, stop_on_interrupt
from photo_darkroom_manager.core import (
    DARKROOM,
    AppFailed,
    BatchDate,
    CommandTemplate,
    Core,
    DarkroomPath,
    DeviceNames,
    Fingerprint,
    NameChange,
    NoMainDevice,
    NoSuchFolder,
    NotReady,
    Outcome,
    PlanChanged,
    Refusal,
    RunInProgress,
    Settings,
    SettingsNotWritten,
    SettingsUnreadable,
    SettingUp,
    StopOrSkip,
    StoppedOnClashes,
    StopSkipOrReplace,
    TransferKind,
    build_core,
    configure_logging,
    open_setup,
)

log = structlog.get_logger(__name__)

PROG = "darkroom"
FORMAT_VERSION = 1

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_USAGE = 2
EXIT_REFUSED = 3
EXIT_NOT_READY = 4
EXIT_NOT_FOUND = 5
EXIT_CANCELLED = 130

ROOT_KEYS = ("darkroom", "showroom", "archive")
CONFIG_KEYS = (*ROOT_KEYS, "devices", "cull_command", "edit_command", "transfer")
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")


@dataclass
class Reply:
    """What a command prints: one JSON document, or text, and an exit code."""

    code: int
    result: object = None
    text: str = ""
    error: dict[str, object] | None = None


class CliError(Exception):
    """A refusal or failure with an exit code, a kind and maybe a fix."""

    def __init__(
        self, code: int, kind: str, message: str, fix: str | None = None
    ) -> None:
        super().__init__(message)
        self.code = code
        self.kind = kind
        self.message = message
        self.fix = fix


@dataclass
class _Context:
    args: argparse.Namespace
    cwd: Path
    stderr: TextIO
    setup: SettingUp
    logs_dir: Path | None
    data_dir: Path | None
    _settings: Settings | None = field(default=None, init=False)
    _core: Core | None = field(default=None, init=False)

    def settings(self) -> Settings:
        """The stored settings; a CliError says how to fix a missing set up."""
        if self._settings is None:
            try:
                stored = self.setup.current()
            except SettingsUnreadable as unreadable:
                raise _not_ready(f"the settings cannot be read: {unreadable}") from None
            if stored is None:
                raise _not_ready("not set up yet: no settings are stored")
            self._settings = stored
        return self._settings

    def core(self) -> Core:
        """The core for the stored settings.

        Raises:
            NotReady: The settings have problems.
        """
        if self._core is None:
            self._core = build_core(
                self.settings(),
                self.setup,
                self.logs_dir / "runs" if self.logs_dir else None,
                self.data_dir,
            )
        return self._core

    def target(self) -> DarkroomPath:
        return resolve(self.args.target, self.cwd, self.settings().darkroom)


def _not_ready(message: str, key: str | None = None) -> CliError:
    if key in ROOT_KEYS:
        fix = f"{PROG} config set {key} PATH"
    elif key == "transfer":
        fix = f"{PROG} config set transfer builtin"
    elif key in CONFIG_KEYS:
        fix = f"{PROG} config set {key} VALUE"
    elif key is None:
        fix = f"{PROG} config set darkroom PATH showroom PATH archive PATH"
    else:
        fix = f"{PROG} status"
    return CliError(EXIT_NOT_READY, "not_ready", message, fix)


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------


def _add_run_options(parser: argparse.ArgumentParser) -> None:
    run = parser.add_mutually_exclusive_group()
    run.add_argument(
        "--yes",
        "--apply",
        dest="yes",
        action="store_true",
        help="say yes in advance: run the action as it is prepared now",
    )
    run.add_argument(
        "--confirm",
        metavar="FINGERPRINT",
        help="run the action only if its plan still has this fingerprint",
    )


_TARGET_HELP = "id:PATH or a path in the darkroom; a bare name is tried as both"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description=(
            "Manage the photo darkroom: inspect folders and run actions. "
            "Commands that change files only preview them unless given "
            "--yes or --confirm."
        ),
    )
    parser.add_argument("--json", action="store_true", help="print one JSON document")
    parser.add_argument(
        "--config", metavar="DIR", help="folder holding the settings file (config.yaml)"
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="count",
        default=0,
        help="log more on stderr (-v info, -vv debug)",
    )
    parser.add_argument(
        "--log-level",
        type=str.upper,
        choices=LOG_LEVELS,
        default="INFO",
        metavar="LEVEL",
        help="level of the log file (default INFO)",
    )
    commands = parser.add_subparsers(dest="command", metavar="COMMAND", required=True)

    commands.add_parser("status", help="show whether the settings are ready and why")

    config = commands.add_parser("config", help="list, read or change settings")
    config_commands = config.add_subparsers(
        dest="config_command", metavar="ACTION", required=True
    )
    config_commands.add_parser("list", help="show every setting and its problems")
    get = config_commands.add_parser("get", help="show one setting")
    get.add_argument("key")
    set_ = config_commands.add_parser(
        "set",
        help="store settings; the first time, give the three areas together",
    )
    set_.add_argument("pairs", nargs="+", metavar="KEY VALUE")

    inspect = commands.add_parser(
        "inspect", help="show a folder, what it holds, its actions and children"
    )
    inspect.add_argument(
        "target",
        nargs="?",
        help=_TARGET_HELP + "; default: the current folder, or the darkroom",
    )
    inspect.add_argument(
        "--depth",
        type=int,
        default=1,
        metavar="N",
        help="levels of children to show (default 1)",
    )

    for name, text in (
        ("open", "show the folder in the file manager"),
        ("cull", "open the folder in the configured cull_command"),
        ("edit", "open the folder in the configured edit_command"),
    ):
        command = commands.add_parser(name, help=text)
        command.add_argument("target", help=_TARGET_HELP)

    for name, text in (
        (
            "tidy",
            "move misplaced photos and videos, with their sidecars, into "
            "PHOTOS/ and VIDEOS/",
        ),
        ("publish", "move the PUBLISH/ files of a batch or a device to the showroom"),
        (
            "archive",
            "move the files of a batch or a folder in one to the archive",
        ),
    ):
        command = commands.add_parser(name, help=text)
        command.add_argument("target", help=_TARGET_HELP)
        command.add_argument(
            "--on-conflict",
            choices=("skip", "replace"),
            help=(
                "what to do with files whose target already exists: skip "
                "them (tidy skips the whole photo or video), or (publish "
                "only) replace them; default: refuse"
            ),
        )
        _add_run_options(command)

    rename = commands.add_parser(
        "rename",
        help="rename a batch, for all its devices; an omitted date or title is kept",
    )
    rename.add_argument("target", help=_TARGET_HELP)
    rename.add_argument("--date", metavar="YYYY-MM[-DD]", help="new date")
    title = rename.add_mutually_exclusive_group()
    title.add_argument("--title", help="new title")
    title.add_argument("--no-title", action="store_true", help="drop the title")
    _add_run_options(rename)

    new_batch = commands.add_parser(
        "new-batch", help="create a batch for devices, or add devices to one"
    )
    new_batch.add_argument(
        "devices",
        nargs="*",
        metavar="DEVICE",
        help="its name; your main device when not given",
    )
    new_batch.add_argument(
        "--date", required=True, metavar="YYYY-MM[-DD]", help="batch date"
    )
    new_batch.add_argument("--title", help="batch title")
    _add_run_options(new_batch)
    return parser


# ---------------------------------------------------------------------------
# Settings commands
# ---------------------------------------------------------------------------


def _stored(setup: SettingUp) -> Settings | None:
    """The stored settings, ``None`` when there are none or they are unreadable."""
    try:
        return setup.current()
    except SettingsUnreadable:
        return None


def _setting(settings: Settings | None, key: str) -> object:
    """A setting as the user sees it: text, or ``None`` when not set."""
    if settings is None:
        return "builtin" if key == "transfer" else None
    value = getattr(settings, key)
    if isinstance(value, CommandTemplate | DeviceNames):
        return value.text
    if isinstance(value, TransferKind):
        return value.value
    return value


def _status(ctx: _Context) -> Reply:
    state = ctx.setup.state()
    settings = _stored(ctx.setup)
    problems = dict(state.problems)
    if state.ready:
        status = "ready"
    elif problems:
        status = "invalid"
    else:
        status = "unconfigured"
        problems = dict.fromkeys(ROOT_KEYS, "missing")
    roots = {key: _render.value_data(_setting(settings, key)) for key in ROOT_KEYS}
    data = {
        "status": status,
        "roots": roots,
        "issues": _render.problems_data(problems),
        "warnings": _render.problems_data(state.warnings),
    }
    lines: list[str] = [f"status: {status}"]
    lines += [f"{key}: {_render.value_text(value)}" for key, value in roots.items()]
    for title, found in (("issues", problems), ("warnings", state.warnings)):
        if found:
            lines.append(f"{title}:")
            lines += _render.problems_text(found)
    return Reply(EXIT_OK, data, "\n".join(lines))


def _config(ctx: _Context) -> Reply:
    args, setup = ctx.args, ctx.setup
    if args.config_command == "set":
        return _config_set(ctx)
    settings = _stored(setup)
    if args.config_command == "list":
        values = {k: _render.value_data(_setting(settings, k)) for k in CONFIG_KEYS}
        state = setup.state()
        lines = [f"{k}: {_render.value_text(v)}" for k, v in values.items()]
        if state.problems:
            lines.append("issues:")
            lines += _render.problems_text(state.problems)
        data = {"values": values, "issues": _render.problems_data(state.problems)}
        return Reply(EXIT_OK, data, "\n".join(lines))
    if args.key not in CONFIG_KEYS:
        raise _unknown_key(args.key)
    value = _setting(settings, args.key)
    data = {"key": args.key, "value": _render.value_data(value)}
    return Reply(EXIT_OK, data, _render.value_text(value))


def _unknown_key(key: str) -> CliError:
    return CliError(
        EXIT_REFUSED,
        "unknown_key",
        f"unknown setting: {key}",
        f"{PROG} config list",
    )


def _parsed(key: str, text: str, cwd: Path) -> object:
    """A setting's new value from what the user typed."""
    if key in ROOT_KEYS:
        return (cwd / Path(text).expanduser()).resolve()
    if key == "transfer":
        try:
            return TransferKind(text)
        except ValueError:
            choices = ", ".join(kind.value for kind in TransferKind)
            raise CliError(
                EXIT_REFUSED, "invalid_value", f"{key}: must be one of: {choices}"
            ) from None
    if not text.strip():
        return None
    if key == "devices":
        devices = DeviceNames(text.strip())
        if wrong := devices.problem():
            raise CliError(EXIT_REFUSED, "invalid_value", f"{key}: {wrong}")
        return devices
    return CommandTemplate(text)


def _config_set(ctx: _Context) -> Reply:
    pairs: list[str] = ctx.args.pairs
    if len(pairs) % 2:
        raise CliError(EXIT_USAGE, "usage", "config set takes KEY VALUE pairs")
    changes: dict[str, object] = {}
    for key, text in zip(pairs[::2], pairs[1::2], strict=True):
        if key not in CONFIG_KEYS:
            raise _unknown_key(key)
        changes[key] = _parsed(key, text, ctx.cwd)

    stored = _stored(ctx.setup)

    def pick(key: str) -> Any:
        if key in changes:
            return changes[key]
        return getattr(stored, key) if stored else None

    areas = {key: pick(key) for key in ROOT_KEYS}
    missing = [key for key, value in areas.items() if value is None]
    if missing:
        raise CliError(
            EXIT_REFUSED,
            "not_set_up",
            f"not set up yet: also give {', '.join(missing)}",
            f"{PROG} config set darkroom PATH showroom PATH archive PATH",
        )
    settings = Settings(
        darkroom=areas["darkroom"],
        showroom=areas["showroom"],
        archive=areas["archive"],
        cull_command=pick("cull_command"),
        edit_command=pick("edit_command"),
        transfer=pick("transfer") or TransferKind.BUILTIN,
        devices=pick("devices"),
    )
    state = ctx.setup.store(settings)
    values = {k: _render.value_data(_setting(settings, k)) for k in changes}
    lines = [f"{k}: {_render.value_text(v)}" for k, v in values.items()]
    lines += _render.problems_text(state.warnings)
    data = {
        "values": values,
        "ready": state.ready,
        "issues": _render.problems_data(state.problems),
        "warnings": _render.problems_data(state.warnings),
    }
    return Reply(EXIT_OK, data, "\n".join(lines))


# ---------------------------------------------------------------------------
# Folder commands
# ---------------------------------------------------------------------------


def _inspect(ctx: _Context) -> Reply:
    args = ctx.args
    core = ctx.core()
    darkroom = ctx.settings().darkroom
    path = default_target(ctx.cwd, darkroom) if args.target is None else ctx.target()
    view = core.overview.folder(path)
    depth = max(args.depth, 0)
    actions = core.overview.actions
    return Reply(
        EXIT_OK,
        _render.view_data(view, actions, depth),
        _render.view_text(view, actions, depth),
    )


def _direct(ctx: _Context) -> Reply:
    command = ctx.args.command
    opening = ctx.core().opening
    path = ctx.target()
    if command == "open":
        path = opening.in_file_manager(path)
        text = f"ok: opened {_render.shown(path)}"
    elif command == "cull":
        path = opening.for_culling(path)
        text = f"ok: started culling {_render.shown(path)}"
    else:
        path = opening.for_editing(path)
        text = f"ok: started editing {_render.shown(path)}"
    data = {
        "kind": "result",
        "action": command,
        "outcome": "ok",
        "id": _render.ident(path),
    }
    return Reply(EXIT_OK, data, text)


# ---------------------------------------------------------------------------
# Changing commands: prepare, then run
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _Request:
    """What the user asked for, parsed; each command reads its own part."""

    path: DarkroomPath = DARKROOM
    change: NameChange = NameChange()
    devices: tuple[str, ...] | None = None
    """``None``: none was named."""
    date: BatchDate | None = None
    title: str | None = None


@dataclass(frozen=True)
class _Planned:
    """How one changing command prepares and runs its use case.

    Args:
        choices: What ``--on-conflict`` may say; ``None``: the use case has
            no clashes to ask about.
        prepare: Calls the use case's ``prepare``.
        run: Calls the use case's ``run``.
    """

    choices: type[Enum] | None
    prepare: Callable[[Core, _Request], Any]
    run: Callable[[Core, _Request, Fingerprint, Any, ConsoleWatch], Any]


def _date(request: _Request) -> BatchDate:
    assert request.date is not None
    return request.date


_PLANNED: dict[str, _Planned] = {
    "tidy": _Planned(
        StopOrSkip,
        lambda core, r: core.tidying.prepare(r.path),
        lambda core, r, fp, choice, watch: core.tidying.run(r.path, fp, choice, watch),
    ),
    "publish": _Planned(
        StopSkipOrReplace,
        lambda core, r: core.publishing.prepare(r.path),
        lambda core, r, fp, choice, watch: core.publishing.run(
            r.path, fp, choice, watch
        ),
    ),
    "archive": _Planned(
        StopOrSkip,
        lambda core, r: core.archiving.prepare(r.path),
        lambda core, r, fp, choice, watch: core.archiving.run(
            r.path, fp, choice, watch
        ),
    ),
    "rename": _Planned(
        None,
        lambda core, r: core.renaming.prepare(r.path, r.change),
        lambda core, r, fp, choice, watch: core.renaming.run(r.path, r.change, fp),
    ),
    "new-batch": _Planned(
        None,
        lambda core, r: core.starting_batch.prepare(r.devices, _date(r), r.title),
        lambda core, r, fp, choice, watch: core.starting_batch.run(
            r.devices, _date(r), r.title, fp
        ),
    ),
}


def _request(ctx: _Context) -> _Request:
    args = ctx.args
    if args.command == "new-batch":
        return _Request(
            devices=tuple(args.devices) or None,
            date=BatchDate.parse(args.date),
            title=args.title,
        )
    path = ctx.target()
    change = NameChange()
    if args.command == "rename":
        date = BatchDate.parse(args.date) if args.date else None
        change = NameChange(date, "" if args.no_title else args.title)
    return _Request(path=path, change=change)


def _choice(spec: _Planned, args: argparse.Namespace) -> Any:
    """The user's answer to clashes: refuse unless ``--on-conflict`` says."""
    if spec.choices is None:
        return None
    given = getattr(args, "on_conflict", None)
    if given is None:
        return spec.choices["STOP"]
    try:
        return spec.choices(given)
    except ValueError:
        allowed = ", ".join(c.value for c in spec.choices if c.value != "stop")
        raise CliError(
            EXIT_USAGE,
            "usage",
            f"{args.command} does not support --on-conflict {given}; "
            f"it supports: {allowed}",
        ) from None


def _quote(arg: str) -> str:
    if arg and all(c.isalnum() or c in "-_./:=" for c in arg):
        return arg
    return '"' + arg.replace('"', '\\"') + '"'


def _confirm_argv(args: argparse.Namespace, preview: Any) -> list[str]:
    """The command that runs *preview*, naming things as the core spells them."""
    if args.command == "new-batch":
        named = preview.devices
    else:
        named = (ID_PREFIX + _render.ident(preview.path),)
    argv = [PROG]
    if args.json:
        argv.append("--json")
    if args.config:
        argv += ["--config", args.config]
    argv += [args.command, *named]
    if getattr(args, "date", None):
        argv += ["--date", args.date]
    if getattr(args, "title", None) is not None:
        argv += ["--title", args.title]
    if getattr(args, "no_title", False):
        argv.append("--no-title")
    if getattr(args, "on_conflict", None):
        argv += ["--on-conflict", args.on_conflict]
    return [*argv, "--confirm", preview.fingerprint]


def _refused(
    data: _render.Data,
    message: str,
    fix: str | None = None,
    held_back: Sequence[str] = (),
) -> Reply:
    """A refused run: the plan as data; as text the reason, and the files in
    *held_back* that caused it."""
    error: dict[str, object] = {"kind": "refused", "message": message}
    lines = [f"refused: {message}", *held_back]
    if fix is not None:
        error["fix"] = fix
        lines.append(f"fix: {fix}")
    return Reply(EXIT_REFUSED, data, "\n".join(lines), error)


def _planned(ctx: _Context) -> Reply:
    args = ctx.args
    spec = _PLANNED[args.command]
    request = _request(ctx)
    choice = _choice(spec, args)
    core = ctx.core()
    preview = spec.prepare(core, request)
    confirm = _confirm_argv(args, preview)
    asks = preview.needs_confirmation
    no_title = getattr(args, "no_title", False)
    data = _render.preview_data(
        args.command, preview, confirm if asks else None, no_title=no_title
    )
    if args.confirm is not None:
        agreed = Fingerprint(args.confirm)
    elif asks and not args.yes:
        shown = " ".join(_quote(a) for a in confirm)
        return Reply(EXIT_OK, data, _render.preview_text(preview, shown))
    else:
        agreed = preview.fingerprint

    what = f"{args.command} {_render.shown(preview.path)}"
    watch = ConsoleWatch(ctx.stderr, what)
    try:
        with stop_on_interrupt(watch):
            report = spec.run(core, request, agreed, choice, watch)
    except StoppedOnClashes:
        assert spec.choices is not None
        allowed = "|".join(c.value for c in spec.choices if c.value != "stop")
        return _refused(
            data,
            "stopped: clashes, as chosen",
            f"choose with --on-conflict {allowed}",
            _render.held_back_text(preview),
        )
    except PlanChanged:
        return _refused(
            data,
            f"plan changed since {agreed} (now {preview.fingerprint}); preview again",
            "preview again, then confirm the new plan",
        )
    except Exception as error:
        if _as_cli_error(error) is not None:
            raise
        log.exception("run_failed", command=args.command)
        return Reply(
            EXIT_FAILED,
            _render.preview_data(args.command, preview, None, no_title=no_title),
            "",
            {"kind": "failed", "message": f"{type(error).__name__}: {error}"},
        )
    return _report_reply(args.command, report)


def _report_reply(command: str, report: Any) -> Reply:
    # A rename or a new batch is one step, done once it reports.
    ended = getattr(report, "outcome", Outcome.DONE)
    if ended is Outcome.STOPPED:
        outcome, code = "cancelled", EXIT_CANCELLED
    elif ended is Outcome.FAILED:
        outcome, code = "failed", EXIT_FAILED
    else:
        outcome, code = "ok", EXIT_OK
    error: dict[str, object] | None = None
    if code != EXIT_OK:
        message = _render.stopped_words(report) or "some files failed"
        error = {"kind": outcome, "message": message}
    return Reply(
        code,
        _render.report_data(command, outcome, report),
        _render.report_text(outcome, report),
        error,
    )


# ---------------------------------------------------------------------------
# Errors and output
# ---------------------------------------------------------------------------


def _as_cli_error(error: Exception) -> CliError | None:
    match error:
        case CliError():
            return error
        case OutsideDarkroomError():
            return CliError(EXIT_NOT_FOUND, "outside_darkroom", str(error))
        case AmbiguousTargetError():
            return CliError(
                EXIT_REFUSED,
                "ambiguous",
                str(error),
                f"use {ID_PREFIX}{_render.ident(error.as_id)} or ./{error.text}",
            )
        case NotReady():
            key = next(iter(error.problems), None)
            return _not_ready(f"the settings are not ready: {error}", key)
        case SettingsUnreadable():
            return _not_ready(f"the settings cannot be read: {error}", "file")
        case SettingsNotWritten():
            message = f"the settings cannot be written: {error}"
            return CliError(EXIT_REFUSED, "refused", message)
        case NoMainDevice():
            return CliError(
                EXIT_USAGE,
                "usage",
                "new-batch: name a device, or your devices in the settings",
                f'{PROG} config set devices "Camera, Phone"',
            )
        case NoSuchFolder():
            return CliError(
                EXIT_NOT_FOUND,
                "not_found",
                str(error),
                f"{PROG} inspect to see the folders",
            )
        case RunInProgress():
            return CliError(EXIT_REFUSED, "busy", str(error))
        case Refusal():
            return CliError(EXIT_REFUSED, "refused", str(error))
        case AppFailed():
            return CliError(EXIT_FAILED, "failed", str(error))
    return None


def _emit(
    reply: Reply, command: str, as_json: bool, stdout: TextIO, stderr: TextIO
) -> None:
    if as_json:
        document: dict[str, object] = {
            "format": FORMAT_VERSION,
            "command": command,
            "ok": reply.code == EXIT_OK,
        }
        if reply.result is not None:
            document["result"] = reply.result
        if reply.error is not None:
            document["error"] = reply.error
        stdout.write(json.dumps(document, indent=2) + "\n")
        return
    if reply.text:
        stdout.write(reply.text + "\n")
    if reply.error is not None and reply.result is None:
        stderr.write(f"error: {reply.error['message']}\n")
        if "fix" in reply.error:
            stderr.write(f"fix: {reply.error['fix']}\n")


def _command_name(args: argparse.Namespace) -> str:
    if args.command == "config":
        return f"config {args.config_command}"
    return args.command


_COMMANDS: dict[str, Callable[[_Context], Reply]] = {
    "status": _status,
    "config": _config,
    "inspect": _inspect,
    "open": _direct,
    "cull": _direct,
    "edit": _direct,
    **dict.fromkeys(_PLANNED, _planned),
}


def _console_level(verbose: int) -> str:
    return "WARNING" if verbose <= 0 else "INFO" if verbose == 1 else "DEBUG"


def run(
    argv: Sequence[str],
    *,
    cwd: Path,
    stdout: TextIO,
    stderr: TextIO,
    logs_dir: Path | None = None,
    data_dir: Path | None = None,
) -> int:
    """Run one command; return its exit code. Never reads input.

    Args:
        argv: The command line without the program name.
        cwd: The folder relative paths are read from.
        stdout: Where the reply goes.
        stderr: Where progress and errors go.
        logs_dir: Where the app log and the run logs go; the user's log
            folder for the app when not given.
        data_dir: Where the run lock is kept; the user's data folder for
            the app when not given.
    """
    parser = build_parser()
    try:
        with redirect_stdout(stdout), redirect_stderr(stderr):
            args = parser.parse_args(list(argv))
    except SystemExit as exit_:
        return EXIT_OK if exit_.code in (0, None) else EXIT_USAGE

    configure_logging(
        args.log_level, logs_dir=logs_dir, console_level=_console_level(args.verbose)
    )
    config_dir = cwd / Path(args.config).expanduser() if args.config else None
    ctx = _Context(args, cwd, stderr, open_setup(config_dir), logs_dir, data_dir)
    try:
        reply = _COMMANDS[args.command](ctx)
    except Exception as error:
        cli_error = _as_cli_error(error)
        if cli_error is None:
            raise
        info: dict[str, object] = {"kind": cli_error.kind, "message": cli_error.message}
        if cli_error.fix is not None:
            info["fix"] = cli_error.fix
        reply = Reply(cli_error.code, error=info)
    _emit(reply, _command_name(args), args.json, stdout, stderr)
    return reply.code
