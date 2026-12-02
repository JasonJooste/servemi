"""What every ServeMI command does before its own work: config, environment check, logging."""

from __future__ import annotations

import json
import logging
import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from pydantic import ValidationError

from servemi.config import ServemiConfig, user_cache_dir, user_config_dir, user_data_dir
from servemi.errors import ServemiError
from servemi.levels.documents import (
    Document,
    check_assignments,
    config_document,
    env_level,
    flag_level,
    importer_document,
    package_document,
    spec_document,
)
from servemi.levels.source import using
from servemi_spec.errors import format_errors
from servemi_spec.yamlconf import (
    Level,
    LevelError,
    YamlError,
    assignments_from_mapping,
    load_yaml_file,
    merge_levels,
    to_plain,
)

log = logging.getLogger("servemi")


@dataclass
class Startup:
    config: ServemiConfig
    warnings: list[str] = field(default_factory=list)


def _user_config_level(environ: Mapping[str, str]) -> Level | None:
    path = user_config_dir(environ) / "config.yaml"
    if not path.is_file():
        return None
    try:
        data = load_yaml_file(path)
    except YamlError as error:
        raise ServemiError(str(error)) from None
    if data is None:
        return None
    if not isinstance(data, dict):
        raise ServemiError(f"{path}: a config file is a mapping of config")
    return Level(f"file {path}", assignments_from_mapping(to_plain(data), f"file:{path}"))


def load_config(
    environ: Mapping[str, str] | None = None,
    *,
    extra_levels: Sequence[Level] = (),
    flags: Sequence[tuple[str, str]] = (),
) -> Startup:
    """ServeMI's config from every level (R-FUNC-CFG-002), with unknown names handled
    (R-FUNC-CFG-008): an unknown environment variable fails unless ``env.reject_unknown`` is false,
    which the levels themselves may set; an unknown file key or flag always fails."""
    environ = os.environ if environ is None else environ
    document = config_document()
    # The defaults that depend on the environment, read from the environment given.
    defaults = {
        "archive_dir": str(user_data_dir(environ) / "archive"),
        "cache_dir": str(user_cache_dir(environ)),
    }
    levels: list[Level] = [Level("defaults", assignments_from_mapping(defaults, "default"))]
    user = _user_config_level(environ)
    if user is not None:
        levels.append(user)
    environment = env_level(document, environ)
    bad_env = check_assignments(document, environment.assignments)
    bad_ids = {id(item) for item, _ in bad_env}
    levels.append(Level(environment.name, [a for a in environment.assignments if id(a) not in bad_ids]))
    levels.extend(extra_levels)
    levels.append(flag_level(document, flags))
    hard = [message for level in levels for _, message in check_assignments(document, level.assignments)]
    if hard:
        raise ServemiError(hard)
    config = build_config(levels)
    warnings: list[str] = []
    unknown = [message for _, message in bad_env]
    unknown += check_documents_env(environ)
    if unknown:
        if config.env.reject_unknown:
            raise ServemiError(unknown)
        warnings.extend(unknown)
    return Startup(config, warnings)


def build_config(levels: Sequence[Level]) -> ServemiConfig:
    try:
        merged = merge_levels(levels)
    except LevelError as error:
        raise ServemiError(error.errors) from None
    try:
        with using(merged.data):
            return ServemiConfig()
    except ValidationError as error:
        raise ServemiError(format_errors(error)) from None


def check_documents_env(environ: Mapping[str, str], documents: Sequence[Document] | None = None) -> list[str]:
    """Unknown ``SERVEMI__SPEC__…``, ``SERVEMI__PACKAGE__…`` and ``SERVEMI__IMPORTER__…`` variables,
    for every command (R-FUNC-CFG-008). Package and importer variables are checked against every
    packager's and importer's config; the one that runs rejects what it doesn't have (MVP-D-029).
    """
    found: list[str] = []
    every = (spec_document(), package_document(), importer_document())
    for document in documents if documents is not None else every:
        found.extend(
            message for _, message in check_assignments(document, env_level(document, environ).assignments)
        )
    return found


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {"level": record.levelname.lower(), "logger": record.name, "message": record.getMessage()},
            ensure_ascii=False,
        )


def configure_logging(config: ServemiConfig) -> None:
    """Logs go to stderr only, at the configured level and format (R-OBS-001)."""
    handler = logging.StreamHandler(sys.stderr)
    if config.log.format == "json":
        handler.setFormatter(_JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    log.handlers[:] = [handler]
    log.setLevel(config.log.level.upper())
    log.propagate = False
