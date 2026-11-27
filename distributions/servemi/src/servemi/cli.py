"""The ``servemi`` command line (R-INT-001, R-INT-002, R-INT-005).

Every command runs with only flags and files and never prompts. Field-path flags
(``--metadata.version 1.2.0``) are taken out of the arguments first, by ServeMI's own parser
(MVP-D-013); the rest are the command's options, a pydantic model parsed by pydantic-settings'
``CliApp``. The spec's and the package config's field flags never appear in ``--help``; ServeMI's
settings and the running importer's settings are listed after the options (MVP-D-029).
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel
from pydantic_settings import CliApp

from servemi import __version__
from servemi.config.documents import (
    Document,
    check_assignments,
    check_package_config_integrity,
    env_level,
    flag_level,
    importer_document,
    load_config_files,
    package_document,
    settings_document,
    spec_document,
)
from servemi.config.flags import split_field_flags
from servemi.config.startup import configure_logging, load_settings, log
from servemi.errors import EXIT_INTERNAL, EXIT_INVALID, ServemiError
from servemi.importer_settings import importer_of
from servemi.settings import ServemiSettings, help_text
from servemi_spec._runtime.yamlconf import SCOPE_TOP_LEVEL, Level, explain_unknown, format_path, parse_path


@dataclass(frozen=True)
class Command:
    name: str
    summary: str
    options: type[BaseModel]
    run: Callable[[Any, CommandLevels], int]
    documents: tuple[str, ...]  # the scopes whose field flags it takes, besides ServeMI's settings
    precheck: Callable[[list[str]], None] | None = None  # on the raw arguments, before anything is read
    help_extra: Callable[[str | None], str] | None = None  # appended to --help; gets the first positional
    config_option: str = "config"  # the option that names the config files
    integrity: bool = False  # config files may carry the integrity block of a generated config
    #: several config options, each with the scopes its files hold and whether they carry an integrity
    #: block: (option, scopes, integrity); replaces ``config_option`` and ``integrity`` when set
    config_options: tuple[tuple[str, tuple[str, ...], bool], ...] = ()


def _commands() -> dict[str, Command]:
    from servemi.commands import import_, import_and_package, package, package_test, spec_validate

    found = [
        Command(
            "import",
            "Import a model into a spec workspace.",
            import_.ImportOptions,
            import_.run,
            ("spec", "importer"),
            precheck=import_.check_interactive_args,
            help_extra=import_.importer_help,
        ),
        Command(
            "package",
            "Package a spec: config, lock, generate and assemble into a package run.",
            package.PackageOptions,
            package.run,
            ("package",),
            config_option="package_config",
            integrity=True,
        ),
        Command(
            "package test",
            "Test a distributable in a clean environment and record test-result.yaml.",
            package_test.PackageTestOptions,
            package_test.run,
            (),
        ),
        Command(
            "import-and-package",
            "Import a model, package it and test the result.",
            import_and_package.ImportAndPackageOptions,
            import_and_package.run,
            ("spec", "importer", "package"),
            precheck=import_.check_interactive_args,
            help_extra=import_.importer_help,
            config_options=(("config", ("spec", "importer"), False), ("package_config", ("package",), True)),
        ),
        Command(
            "spec validate",
            "Check a spec: its fields, its integrity block and its files.",
            spec_validate.SpecValidateOptions,
            spec_validate.run,
            (),
        ),
    ]
    return {command.name: command for command in found}


def _help(commands: dict[str, Command]) -> str:
    width = max(len(name) for name in commands) + 2
    lines = ["usage: servemi <command> [options]", "", "commands:"]
    lines += [f"  {name.ljust(width)}{command.summary}" for name, command in commands.items()]
    lines += ["", "Run `servemi <command> --help` for a command's options."]
    return "\n".join(lines) + "\n"


def _document(scope: str, options: BaseModel | None = None) -> Document:
    """The command's document for ``scope``; the importer's follows the command's ``source``."""
    if scope == "importer":
        return importer_document(getattr(options, "source", None))
    return {"spec": spec_document, "package": package_document}[scope]()


@dataclass
class CommandLevels:
    """The levels the command line gives a command: each document's field flags, and the part of
    each ``--config`` file that belongs to each document (one level per file)."""

    flags: dict[str, Level]
    files: dict[str, list[Level]]
    settings: ServemiSettings | None = None


def _scopes(command: Command) -> dict[str, frozenset[str]]:
    scopes = {"servemi": settings_document().first_segments()}
    for scope in command.documents:
        scopes[scope] = _document(scope).first_segments()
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


def _document_flag_levels(
    command: Command, flags: dict[str, list[tuple[str, str]]], options: BaseModel
) -> dict[str, Level]:
    """Each document's field flags as a level, checked now: a typo fails before any work."""
    levels: dict[str, Level] = {}
    errors: list[str] = []
    for scope in command.documents:
        document = _document(scope, options)
        try:
            level = flag_level(document, flags.get(scope, []))
        except ServemiError as error:
            errors.extend(error.messages)
            continue
        errors.extend(_checked(document, level.assignments, options))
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
        if command.precheck is not None:
            command.precheck(rest)
        flags, remaining = split_field_flags(rest, _scopes(command))
        options = _parse(command, remaining)
        if options is None:
            return 0
        _foreign(command, flags.pop("foreign"))
        levels = _document_flag_levels(command, flags, options)
        files = _config_file_levels(command, options)
        _check_importer_env(command, options)
        startup = load_settings(extra_levels=files.pop("servemi", []), flags=flags.pop("servemi"))
        configure_logging(startup.settings)
        for warning in startup.warnings:
            log.warning(warning)
        return command.run(options, CommandLevels(levels, files, startup.settings))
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
    sets = command.config_options or ((command.config_option, command.documents, command.integrity),)
    levels: dict[str, list[Level]] = {}
    errors: list[str] = []
    for option, scopes, integrity in sets:
        paths = getattr(options, option, None) or []
        documents = {scope: _document(scope, options) for scope in scopes}
        documents["servemi"] = settings_document()
        found = load_config_files(
            paths, documents, verify_integrity=check_package_config_integrity if integrity else None
        )
        for scope, scope_levels in found.items():
            levels.setdefault(scope, []).extend(scope_levels)
            errors.extend(
                message
                for level in scope_levels
                for message in _checked(documents[scope], level.assignments, options)
            )
    if errors:
        raise ServemiError(errors)
    return levels


def _checked(document: Document, assignments: Sequence[Any], options: BaseModel) -> list[str]:
    """``check_assignments``, saying so when a setting is another importer's (MVP-D-029)."""
    messages = []
    for item, message in check_assignments(document, assignments):
        others = importer_of(item.path) if document.scope == "importer" else []
        if others:
            source = getattr(options, "source", None)
            message = (
                message.split(" (no field")[0] if message.startswith("unknown ") else message.split(":")[0]
            )
            owner = ", ".join(others)
            message = (
                f"{message}: {format_path(item.path)} is a setting of the {owner} importer, not of {source}"
            )
        messages.append(message)
    return messages


def _check_importer_env(command: Command, options: BaseModel) -> None:
    """``SERVEMI__IMPORTER__…`` must be settings of the importer that runs (the start-up check has
    already made sure each is some importer's)."""
    if "importer" not in command.documents:
        return
    document = _document("importer", options)
    errors = [
        message
        for message in _checked(document, env_level(document, os.environ).assignments, options)
        if " is a setting of the " in message
    ]
    if errors:
        raise ServemiError(errors)


def _parse(command: Command, args: list[str]) -> BaseModel | None:
    if any(arg in ("-h", "--help") for arg in args):
        try:
            CliApp.run(command.options, cli_args=["--help"])  # prints the command's options, then exits
        except SystemExit:
            pass
        sys.stdout.write(help_text())
        if command.help_extra is not None:
            positional = next((arg for arg in args if not arg.startswith("-")), None)
            sys.stdout.write(command.help_extra(positional))
        return None
    return CliApp.run(command.options, cli_args=args)
