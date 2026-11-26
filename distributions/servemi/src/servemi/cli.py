"""The ``servemi`` command line (R-INT-001, R-INT-002, R-INT-005).

Every command runs with only flags and files and never prompts. Field-path flags
(``--metadata.version 1.2.0``) are taken out of the arguments first, by ServeMI's own parser
(MVP-D-013); the rest are the command's options, a pydantic model parsed by pydantic-settings'
``CliApp``. Field flags never appear in ``--help``.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel
from pydantic_settings import CliApp

from servemi import __version__
from servemi.config.documents import (
    check_assignments,
    flag_level,
    importer_document,
    load_config_files,
    settings_document,
    spec_document,
)
from servemi.config.flags import split_field_flags
from servemi.config.startup import configure_logging, load_settings, log
from servemi.errors import EXIT_INTERNAL, EXIT_INVALID, ServemiError
from servemi.settings import help_text
from servemi_spec._runtime.yamlconf import SCOPE_TOP_LEVEL, Level, explain_unknown, parse_path


@dataclass(frozen=True)
class Command:
    name: str
    summary: str
    options: type[BaseModel]
    run: Callable[[Any, CommandLevels], int]
    documents: tuple[str, ...]  # the scopes whose field flags it takes, besides ServeMI's settings
    precheck: Callable[[Any], None] | None = None  # runs first, before any level is read
    help_extra: Callable[[], str] | None = None  # appended to the command's --help


def _commands() -> dict[str, Command]:
    from servemi.commands import import_

    found = [
        Command(
            "import",
            "Import a model into a spec workspace.",
            import_.ImportOptions,
            import_.run,
            ("spec", "importer"),
            precheck=import_.check_interactive,
            help_extra=import_.importer_help,
        ),
    ]
    return {command.name: command for command in found}


def _help(commands: dict[str, Command]) -> str:
    width = max(len(name) for name in commands) + 2
    lines = ["usage: servemi <command> [options]", "", "commands:"]
    lines += [f"  {name.ljust(width)}{command.summary}" for name, command in commands.items()]
    lines += ["", "Run `servemi <command> --help` for a command's options."]
    return "\n".join(lines) + "\n"


_DOCUMENTS = {"spec": spec_document, "importer": importer_document}


@dataclass
class CommandLevels:
    """The levels the command line gives a command: each document's field flags, and the part of
    each ``--config`` file that belongs to each document (one level per file)."""

    flags: dict[str, Level]
    files: dict[str, list[Level]]


def _scopes(command: Command) -> dict[str, frozenset[str]]:
    scopes = {"servemi": settings_document().first_segments()}
    for scope in command.documents:
        scopes[scope] = _DOCUMENTS[scope]().first_segments()
    # Fields of the scopes this command doesn't build: refused, saying where they belong (R-FUNC-CFG-003).
    taken = frozenset().union(*scopes.values())
    others = frozenset().union(*SCOPE_TOP_LEVEL.values()) - taken - {"packager", "integrity"}
    scopes["foreign"] = others
    return scopes


def _foreign(command: Command, flags: list[tuple[str, str]]) -> None:
    current = command.documents[0] if command.documents else "servemi"
    errors = []
    for flag, _ in flags:
        try:
            path = parse_path(flag.removeprefix("--").replace("-", "_"))
        except ValueError:
            path = (flag.removeprefix("--"),)
        errors.append(f"unknown flag {flag} ({explain_unknown(path, current)})")
    if errors:
        raise ServemiError(errors)


def _document_flag_levels(command: Command, flags: dict[str, list[tuple[str, str]]]) -> dict[str, Level]:
    """Each document's field flags as a level, checked now: a typo fails before any work."""
    levels: dict[str, Level] = {}
    errors: list[str] = []
    for scope in command.documents:
        document = _DOCUMENTS[scope]()
        try:
            level = flag_level(document, flags.get(scope, []))
        except ServemiError as error:
            errors.extend(error.messages)
            continue
        errors.extend(message for _, message in check_assignments(document, level.assignments))
        levels[scope] = level
    if errors:
        raise ServemiError(errors)
    return levels


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    commands = _commands()
    if not args or args[0] in ("-h", "--help"):
        sys.stdout.write(_help(commands))
        return 0 if args else EXIT_INVALID
    if args[0] == "--version":
        sys.stdout.write(f"servemi {__version__}\n")
        return 0
    name = " ".join(args[:2]) if " ".join(args[:2]) in commands else args[0]
    command = commands.get(name)
    if command is None:
        sys.stderr.write(f"servemi: unknown command '{args[0]}'\n\n{_help(commands)}")
        return EXIT_INVALID
    rest = args[len(name.split()) :]
    try:
        flags, remaining = split_field_flags(rest, _scopes(command))
        options = _parse(command, remaining)
        if options is None:
            return 0
        if command.precheck is not None:
            command.precheck(options)
        _foreign(command, flags.pop("foreign"))
        levels = _document_flag_levels(command, flags)
        files = _config_file_levels(command, options)
        startup = load_settings(extra_levels=files.pop("servemi", []), flags=flags.pop("servemi"))
        configure_logging(startup.settings)
        for warning in startup.warnings:
            log.warning(warning)
        return command.run(options, CommandLevels(levels, files))
    except ServemiError as error:
        for message in error.messages:
            sys.stderr.write(f"servemi {name}: {message}\n")
        return error.exit_code
    except SystemExit as exit_:  # argparse inside CliApp: usage errors and --help
        return exit_.code if isinstance(exit_.code, int) else EXIT_INVALID
    except Exception as error:  # noqa: BLE001 - one line, not a traceback, for an internal error
        sys.stderr.write(f"servemi {name}: internal error: {type(error).__name__}: {error}\n")
        return EXIT_INTERNAL


def _config_file_levels(command: Command, options: BaseModel) -> dict[str, list[Level]]:
    """The command's ``--config`` files, split between its documents and ServeMI's settings."""
    paths = getattr(options, "config", None) or []
    documents = {scope: _DOCUMENTS[scope]() for scope in command.documents}
    documents["servemi"] = settings_document()
    levels = load_config_files(paths, documents)
    errors = [
        message
        for scope, scope_levels in levels.items()
        for level in scope_levels
        for _, message in check_assignments(documents[scope], level.assignments)
    ]
    if errors:
        raise ServemiError(errors)
    return levels


def _parse(command: Command, args: list[str]) -> BaseModel | None:
    if any(arg in ("-h", "--help") for arg in args):
        try:
            CliApp.run(command.options, cli_args=["--help"])  # prints the command's options, then exits
        except SystemExit:
            pass
        sys.stdout.write(help_text())
        if command.help_extra is not None:
            sys.stdout.write(command.help_extra())
        return None
    return CliApp.run(command.options, cli_args=args)
