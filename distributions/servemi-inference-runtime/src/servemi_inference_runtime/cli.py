"""The command line (MVP-V-008): ``predict``, ``serve --stdio``, ``fetch``, ``test`` and ``--version``.

This module holds no prediction logic: it reads the settings, builds the wrapper and calls it.
Every value-setting option is a settings field (``--device``, ``--artifacts-dir``,
``--log.level``, ``--inference-args.<name>``…) or one of ``--config FILE``; the rest are
the commands' own options.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .config import SETTABLE, PackageSettings, load_config
from .wire import (
    InternalFailure,
    InvalidInput,
    WireError,
    dumps,
    error_document,
    loads,
)
from .wrapper import Wrapper

__all__ = ["main"]

HELP = """\
usage: {package} [--version] [--config FILE]... [settings] <command> [options]

commands:
  predict [--batch] [--input-json PATH] [--input-file FIELD=PATH]...
                      read a request from stdin (or PATH), write one JSON response to stdout
  serve --stdio       serve length-prefixed requests on stdin and stdout
  fetch [--artifact NAME=PATH]...
                      download and verify the artifacts (PATH: use a local file or directory)
  test                run the examples of the spec: PASS <name> or FAIL <name> per example

settings (any of them can also be set in a config file or as {prefix}__<SETTING>):
  --device, --codec, --artifacts-dir, --artifact-sources, --log.level, --log.format,
  --inference-args.<name>, --env.reject-unknown

exit codes:
  0 success   1 internal error   2 invalid input or usage
  3 model error (an exception from the model's code)
  4 environment or setup error (missing or unverified artifacts, bad config, unusable hardware)
"""

_COMMANDS = ("predict", "serve", "fetch", "test")


class _Args:
    def __init__(self) -> None:
        self.command: str | None = None
        self.config_files: list[str] = []
        self.flags: list[tuple[str, str]] = []
        self.batch = False
        self.stdio = False
        self.input_json: str | None = None
        self.input_files: list[str] = []
        self.artifacts: list[str] = []
        self.version = False
        self.help = False


def _first_segment(token: str) -> str:
    return token.removeprefix("--").split("=", 1)[0].split(".", 1)[0].split("[", 1)[0].replace("-", "_")


def parse(argv: Sequence[str]) -> _Args:
    args = _Args()
    tokens = list(argv)
    index = 0

    def value(name: str, inline: str | None) -> str:
        nonlocal index
        if inline is not None:
            return inline
        if index >= len(tokens):
            raise InvalidInput(f"{name} needs a value")
        index += 1
        return tokens[index - 1]

    while index < len(tokens):
        token = tokens[index]
        index += 1
        name, equals, inline = token.partition("=")
        inline_value = inline if equals else None
        if token in ("-h", "--help"):
            args.help = True
        elif token == "--version":
            args.version = True
        elif name == "--config":
            args.config_files.append(value(name, inline_value))
        elif name == "--batch" and args.command == "predict":
            args.batch = True
        elif name == "--stdio" and args.command == "serve":
            args.stdio = True
        elif name == "--input-json" and args.command == "predict":
            args.input_json = value(name, inline_value)
        elif name == "--input-file" and args.command == "predict":
            args.input_files.append(value(name, inline_value))
        elif name == "--artifact" and args.command == "fetch":
            args.artifacts.append(value(name, inline_value))
        elif token.startswith("--") and _first_segment(token) in SETTABLE:
            flag = name
            args.flags.append((flag, value(flag, inline_value)))
        elif token.startswith("-"):
            raise InvalidInput(f"unknown option {token}; see --help")
        elif args.command is None and token in _COMMANDS:
            args.command = token
        else:
            raise InvalidInput(f"unexpected argument {token!r}; see --help")
    return args


def _configure_logging(config: PackageSettings) -> None:
    class JsonFormatter(logging.Formatter):
        def format(self, record: logging.LogRecord) -> str:
            return json.dumps(
                {"level": record.levelname.lower(), "logger": record.name, "message": record.getMessage()},
                ensure_ascii=False,
            )

    handler = logging.StreamHandler(sys.stderr)
    if config.log.format == "json":
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(config.log.level.upper())


def _read_request(args: _Args, wrapper_class: Any) -> bytes:
    if args.input_json and args.input_json != "-":
        try:
            body = Path(args.input_json).read_bytes()
        except OSError as error:
            raise InvalidInput(f"--input-json {args.input_json}: {error.strerror or error}") from None
    else:
        body = sys.stdin.buffer.read()
    if not args.input_files:
        return body
    if args.batch:
        raise InvalidInput("--input-file can't be used with --batch")
    document = loads(body) if body.strip() else {"inputs": {}}
    if not isinstance(document, dict):
        raise InvalidInput("the request must be a JSON object")
    inputs = document.setdefault("inputs", {})
    fields = wrapper_class.info.schema.Inputs.model_fields
    for item in args.input_files:
        field, equals, path = item.partition("=")
        if not equals or not field or not path:
            raise InvalidInput(f"--input-file {item!r}: expected FIELD=PATH")
        if field not in fields:
            raise InvalidInput(f"--input-file {field}: there is no input named {field}")
        if not _is_bytes(fields[field].annotation):
            raise InvalidInput(f"--input-file {field}: input {field} is not a bytes field")
        try:
            inputs[field] = base64.b64encode(Path(path).read_bytes()).decode("ascii")
        except OSError as error:
            raise InvalidInput(f"--input-file {field}: {error.strerror or error}") from None
    return json.dumps(document).encode("utf-8")


def _is_bytes(annotation: Any) -> bool:
    import typing

    if annotation is bytes:
        return True
    if typing.get_origin(annotation) is typing.Annotated:
        return _is_bytes(typing.get_args(annotation)[0])
    return False


def _configured(args: _Args, wrapper_class: type[Wrapper]) -> PackageSettings:
    config, warnings = load_config(
        wrapper_class.info.config_class, config_files=args.config_files, flags=args.flags
    )
    _configure_logging(config)
    for warning in warnings:
        logging.getLogger("servemi.package").warning(warning)
    return config


def _run(args: _Args, wrapper_class: type[Wrapper]) -> int:
    if args.version:
        print(wrapper_class.version_text())
        return 0
    if args.help or args.command is None:
        print(HELP.format(package=wrapper_class.info.name, prefix=wrapper_class.info.env_prefix), end="")
        return 0 if args.help else 2
    if args.command == "serve":
        if not args.stdio:
            raise InvalidInput("serve needs --stdio")
        from .serve import serve_stdio

        config = _configured(args, wrapper_class)
        return serve_stdio(lambda: wrapper_class(config))
    config = _configured(args, wrapper_class)
    if args.command == "fetch":
        replacements: dict[str, Path] = {}
        for item in args.artifacts:
            name, equals, path = item.partition("=")
            if not equals or not name or not path:
                raise InvalidInput(f"--artifact {item!r}: expected NAME=PATH")
            replacements[name] = Path(path)
        wrapper_class.fetch(config, replacements=replacements)
        print(f"artifacts are in {config.artifacts_dir}")
        return 0
    channel = _own_stdout()  # what the model prints must not mix with our output
    if args.command == "test":
        wrapper = wrapper_class(config)
        from .testing import run_examples

        report = run_examples(wrapper, wrapper_class.info.directory, echo=True, out=channel)
        channel.flush()
        return 0 if report.passed else 3
    # predict
    from .predict import run_json

    body = _read_request(args, wrapper_class)
    wrapper = wrapper_class(config)
    channel.buffer.write(run_json(wrapper, body, batch=args.batch) + b"\n")
    channel.flush()
    return 0


_CHANNEL: list[Any] = []


def _own_stdout() -> Any:
    """A text stream on the real stdout; ``sys.stdout`` and fd 1 then go to stderr (R-INT-020)."""
    channel = os.fdopen(os.dup(1), "w", encoding="utf-8", newline="\n")
    sys.stdout.flush()
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    _CHANNEL[:] = [channel]
    return channel


def main(wrapper_class: type[Wrapper], argv: Sequence[str] | None = None) -> int:
    """The command line of a generated package: ``python -m <module>`` calls this with its wrapper."""
    args: _Args | None = None
    try:
        args = parse(sys.argv[1:] if argv is None else argv)
        return _run(args, wrapper_class)
    except WireError as error:
        failure: WireError = error
    except Exception as error:
        failure = InternalFailure(f"{type(error).__name__}: {error}")
    lines = (
        [e["message"] for e in failure.errors if not e["path"]] if failure.code == "environment_error" else []
    )
    for line in lines or [failure.message]:
        print(f"error: {line}", file=sys.stderr)
    if args is not None and args.command == "predict":
        _error_out(failure)
    return failure.exit_code


def _error_out(failure: WireError) -> None:
    """The one error document of a failed ``predict``, on the real stdout."""
    stream = _CHANNEL[0] if _CHANNEL else sys.stdout
    stream.write(dumps(error_document(failure)) + "\n")
    stream.flush()
