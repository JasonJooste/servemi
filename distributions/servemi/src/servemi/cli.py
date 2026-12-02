"""The ``servemi`` command line (R-INT-001, R-INT-002, R-INT-005).

Every command runs with only flags and files and never prompts. Field-path flags
(``--metadata.version 1.2.0``) are taken out of the arguments first, by ServeMI's own parser
(MVP-D-013); the rest are the command's options, a pydantic model parsed by pydantic-settings'
``CliApp``. The spec's and the package config's field flags never appear in ``--help``; ServeMI's
config and the running importer's config fields are listed after the options (MVP-D-029).
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel
from pydantic_settings import CliApp, CliSettingsSource

from servemi import __version__
from servemi.config import ServemiConfig, help_text
from servemi.errors import EXIT_INTERNAL, EXIT_INVALID, ServemiError
from servemi.importer_config import importer_of
from servemi.levels.documents import (
    Document,
    check_assignments,
    check_package_config_integrity,
    config_document,
    env_level,
    flag_level,
    importer_document,
    load_config_files,
    package_document,
    spec_document,
)
from servemi.levels.flags import split_field_flags
from servemi.levels.startup import configure_logging, load_config, log
from servemi_spec.yamlconf import SCOPE_TOP_LEVEL, Level, explain_unknown, format_path, parse_path


@dataclass(frozen=True)
class Command:
    name: str
    summary: str
    options: type[BaseModel]
    run: Callable[[Any, CommandLevels], int]
    documents: tuple[str, ...]  # the scopes whose field flags it takes, besides ServeMI's config
    precheck: Callable[[list[str]], None] | None = None  # on the raw arguments, before anything is read
    help_extra: Callable[[str | None], str] | None = None  # appended to --help; gets the first positional
    config_option: str = "config"  # the option that names the config files
    integrity: bool = False  # config files may carry the integrity block of a generated config
    #: several config options, each with the scopes its files hold and whether they carry an integrity
    #: block: (option, scopes, integrity); replaces ``config_option`` and ``integrity`` when set
    config_options: tuple[tuple[str, tuple[str, ...], bool], ...] = ()
    #: the words that follow the command, each naming one of the fixed first-party tools: the field of
    #: the options each fills and the table of names it comes from (MVP-D-060)
    words: tuple[tuple[str, str], ...] = ()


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
            words=(("source", "importer"),),
        ),
        Command(
            "package",
            "Package a spec: config, lock, generate and assemble into a package run.",
            package.PackageOptions,
            package.run,
            ("package",),
            config_option="package_config",
            integrity=True,
            words=(("packager", "packager"),),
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
            words=(("source", "importer"), ("packager", "packager")),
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
    shown = {
        name: name + "".join(f" <{kind}>" for _, kind in command.words) for name, command in commands.items()
    }
    width = max(len(text) for text in shown.values()) + 2
    lines = ["usage: servemi <command> [options]", "", "commands:"]
    lines += [f"  {shown[name].ljust(width)}{command.summary}" for name, command in commands.items()]
    lines += [
        "",
        "Every importer and packager is also a command of its own, named after its distribution:",
        "servemi-import-python, servemi-import-mlflow, servemi-package-python, servemi-package-deb and",
        "servemi-package-rest (`servemi package deb <spec>` is `servemi-package-deb <spec>`).",
        "",
        "Run `servemi <command> --help` for a command's options.",
    ]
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
    config: ServemiConfig | None = None


def _scopes(command: Command) -> dict[str, frozenset[str]]:
    scopes = {"servemi": config_document().first_segments()}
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


def main(argv: Sequence[str] | None = None, *, prog: str | None = None) -> int:
    """``prog`` is the name of a per-distribution command (``servemi-package-deb``) that runs this one."""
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
    label = prog or f"servemi {name}"
    try:
        if command.precheck is not None:
            command.precheck(rest)  # -i first, before even the importer's name is read (R-INT-002)
        chosen, rest = _take_words(command, rest)
        flags, remaining = split_field_flags(rest, _scopes(command))
        options = _parse(command, remaining, chosen, prog or " ".join(["servemi", name, *chosen.values()]))
        if options is None:
            return 0
        _foreign(command, flags.pop("foreign"))
        levels = _document_flag_levels(command, flags, options)
        files = _config_file_levels(command, options)
        _check_importer_env(command, options)
        startup = load_config(extra_levels=files.pop("servemi", []), flags=flags.pop("servemi"))
        configure_logging(startup.config)
        for warning in startup.warnings:
            log.warning(warning)
        return command.run(options, CommandLevels(levels, files, startup.config))
    except ServemiError as error:
        for message in error.messages:
            sys.stderr.write(f"{label}: {message}\n")
        return error.exit_code
    except SystemExit as exit_:  # argparse inside CliApp: usage errors and --help
        return exit_.code if isinstance(exit_.code, int) else EXIT_INVALID
    except Exception as error:  # noqa: BLE001 - one line, not a traceback, for an internal error
        sys.stderr.write(f"{label}: internal error: {type(error).__name__}: {error}\n")
        return EXIT_INTERNAL


def run_tool(label: str, *words: str) -> int:
    """A per-distribution command (``servemi-package-deb``) is ``servemi package deb`` under its own name
    (MVP-D-060)."""
    return main([*words, *sys.argv[1:]], prog=label)


def import_python() -> int:
    """The ``servemi-import-python`` command: the pure-Python importer ships in ``servemi`` itself."""
    return run_tool("servemi-import-python", "import", "python")


def _config_file_levels(command: Command, options: BaseModel) -> dict[str, list[Level]]:
    """The command's ``--config`` files, split between its documents and ServeMI's config."""
    sets = command.config_options or ((command.config_option, command.documents, command.integrity),)
    levels: dict[str, list[Level]] = {}
    errors: list[str] = []
    for option, scopes, integrity in sets:
        paths = getattr(options, option, None) or []
        documents = {scope: _document(scope, options) for scope in scopes}
        documents["servemi"] = config_document()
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
    """``SERVEMI__IMPORTER__…`` must be config of the importer that runs (the start-up check has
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


def _take_words(command: Command, args: list[str]) -> tuple[dict[str, str], list[str]]:
    """The importer and packager names that follow the command (``servemi package deb <spec>``)."""
    from servemi.importers import IMPORTERS
    from servemi.packagers import PACKAGERS

    tables = {"importer": IMPORTERS, "packager": PACKAGERS}
    chosen: dict[str, str] = {}
    for field, kind in command.words:
        if not args or args[0].startswith("-"):
            if any(arg in ("-h", "--help") for arg in args):
                break
            raise ServemiError(
                f"name the {kind} first: {', '.join(tables[kind])} (e.g. `servemi {command.name} "
                f"{next(iter(tables[kind]))} …`)",
                exit_code=EXIT_INVALID,
            )
        if args[0] not in tables[kind]:
            raise ServemiError(
                f"no {kind} '{args[0]}'; available: {', '.join(tables[kind])}",
                exit_code=EXIT_INVALID,
            )
        chosen[field], args = args[0], args[1:]
    return chosen, args


def _parse(command: Command, args: list[str], chosen: dict[str, str], prog: str) -> BaseModel | None:
    source = CliSettingsSource(command.options, cli_prog_name=prog)
    if any(arg in ("-h", "--help") for arg in args):
        try:
            CliApp.run(command.options, cli_args=["--help"], cli_settings_source=source)
        except SystemExit:
            pass
        sys.stdout.write(help_text(command.name))
        if command.help_extra is not None:
            sys.stdout.write(command.help_extra(chosen.get("source")))
        return None
    given = [item for field, value in chosen.items() for item in (f"--{field}", value)]
    return CliApp.run(command.options, cli_args=[*given, *args], cli_settings_source=source)
