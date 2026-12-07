"""The helpers a generated ``cli.py`` calls (MVP-V-008, MVP-D-055).

The command line itself (its commands, options and config flags, parsed with ``argparse``) is
written out in each package's ``cli.py``. This module holds what is the same for every package:
an ``ArgumentParser`` whose usage errors are wire errors (exit 2), loading the config from its
levels and setting up logging, reading a ``predict`` request, keeping stdout for the response,
and turning a failure into its exit code (R-INT-021).
"""

import argparse
import base64
import json
import logging
import os
import sys
import typing
from collections.abc import Sequence
from pathlib import Path
from typing import Any, NoReturn, TypeVar

from pydantic import BaseModel

from .config import RuntimeConfig, load_config
from .wire import InternalFailure, InvalidInput, WireError, dumps, error_document, loads

__all__ = [
    "ArgumentParser",
    "artifact_replacements",
    "configure",
    "fail",
    "own_stdout",
    "read_request",
    "config_flags",
]

log = logging.getLogger("servemi.package")

C = TypeVar("C", bound=RuntimeConfig)


class ArgumentParser(argparse.ArgumentParser):
    """``argparse.ArgumentParser`` whose usage errors are an :class:`InvalidInput` (exit 2), so a
    failed ``predict`` still writes its error document. Flags are never abbreviated: on Python
    before 3.13 an abbreviation after the command could also match a flag of the main parser."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs.setdefault("allow_abbrev", False)
        super().__init__(*args, **kwargs)

    def parse_args(self, args: Sequence[str] | None = None, namespace: Any = None) -> Any:  # type: ignore[override]
        """As ``argparse``'s, but a flag with a snake_case segment names its kebab-case spelling."""
        tokens = list(sys.argv[1:] if args is None else args)
        snake = [t.split("=")[0] for t in tokens if t.startswith("--") and "_" in t.split("=")[0]]
        if snake:
            kebab = ", ".join(flag.replace("_", "-") for flag in snake)
            raise InvalidInput(f"unknown flag {', '.join(snake)}: use {kebab}")
        return super().parse_args(tokens, namespace)

    def error(self, message: str) -> NoReturn:
        raise InvalidInput(f"{message}; see --help")


#: The suffix of the names under which the package's ``cli.py`` keeps the config given after the
#: command, apart from those given before it.
AFTER = "@after"


def config_flags(args: argparse.Namespace, flags: Sequence[str]) -> list[tuple[str, str]]:
    """The ``(flag, value)`` pairs of the config flags given on the command line, before or after
    the command. A flag given twice is an error, as two assignments of one path in one level are
    (MVP-V-006)."""
    given = vars(args)
    pairs = []
    for flag in flags:
        values = [*(given.get(flag) or []), *(given.get(flag + AFTER) or [])]
        if len(values) > 1:
            raise InvalidInput(f"{flag} is given {len(values)} times ({', '.join(values)}); give it once")
        if values:
            pairs.append((flag, values[0]))
    return pairs


def _configure_logging(config: RuntimeConfig) -> None:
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


def configure(config_class: type[C], config_files: Sequence[str], flags: Sequence[tuple[str, str]]) -> C:
    """The config from every level (defaults, config files, ``<PREFIX>__…`` variables, the
    ``--config`` files, the flags; MVP-V-006), with logging set up from it."""
    config, warnings = load_config(config_class, config_files=config_files, flags=flags)
    _configure_logging(config)
    for warning in warnings:
        log.warning(warning)
    return config  # type: ignore[return-value]  # load_config returns an instance of config_class


def _is_bytes(annotation: Any) -> bool:
    if annotation is bytes:
        return True
    if typing.get_origin(annotation) is typing.Annotated:
        return _is_bytes(typing.get_args(annotation)[0])
    return False


def read_request(
    input_json: str | None, input_files: Sequence[str], *, batch: bool, inputs_class: type[BaseModel]
) -> bytes:
    """The request document of ``predict``: from ``--input-json PATH`` or stdin, with each
    ``--input-file FIELD=PATH`` put in as that bytes input (R-FUNC-SPEC-018)."""
    if input_json and input_json != "-":
        try:
            body = Path(input_json).read_bytes()
        except OSError as error:
            raise InvalidInput(f"--input-json {input_json}: {error.strerror or error}") from None
    else:
        body = sys.stdin.buffer.read()
    if not input_files:
        return body
    if batch:
        raise InvalidInput("--input-file can't be used with --batch")
    document = loads(body) if body.strip() else {"inputs": {}}
    if not isinstance(document, dict):
        raise InvalidInput("the request must be a JSON object")
    inputs = document.setdefault("inputs", {})
    fields = inputs_class.model_fields
    for item in input_files:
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


def artifact_replacements(items: Sequence[str]) -> dict[str, Path]:
    """``fetch --artifact NAME=PATH`` as a mapping of artifact name to local file or directory."""
    replacements: dict[str, Path] = {}
    for item in items:
        name, equals, path = item.partition("=")
        if not equals or not name or not path:
            raise InvalidInput(f"--artifact {item!r}: expected NAME=PATH")
        replacements[name] = Path(path)
    return replacements


_CHANNEL: list[Any] = []


def own_stdout() -> Any:
    """A text stream on the real stdout, for the command's own output; ``sys.stdout`` and fd 1
    then go to stderr, so what the model prints can't mix with it (R-INT-020)."""
    channel = os.fdopen(os.dup(1), "w", encoding="utf-8", newline="\n")
    sys.stdout.flush()
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    _CHANNEL[:] = [channel]
    return channel


def fail(error: BaseException, *, predict: bool) -> int:
    """Report a failure and return its exit code: one ``error:`` line per problem on stderr, and
    for ``predict`` the error document on stdout (MVP-V-012). Anything that isn't a
    :class:`WireError` is an internal error (exit 1)."""
    failure = error if isinstance(error, WireError) else InternalFailure(f"{type(error).__name__}: {error}")
    lines = (
        [e["message"] for e in failure.errors if not e["path"]] if failure.code == "environment_error" else []
    )
    for line in lines or [failure.message]:
        print(f"error: {line}", file=sys.stderr)
    if predict:
        stream = _CHANNEL[0] if _CHANNEL else sys.stdout
        stream.write(dumps(error_document(failure)) + "\n")
        stream.flush()
    return failure.exit_code
