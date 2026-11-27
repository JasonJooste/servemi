# SPDX-License-Identifier: MIT-0
"""A generated package's settings (MVP-V-006): levels, the merge rule and unknown names.

The levels, lowest first, are the defaults, the config files read automatically
(``/etc/<pkg>/config.yaml``, then ``$XDG_CONFIG_HOME/<pkg>/config.yaml``), the environment
(``<PREFIX>__…``), the ``--config`` files and the flags. ``<Wrapper>Config(**fields)`` reads none of
them (R-INT-022); :func:`load_config` and the wrapper's ``from_env`` do.
"""

from __future__ import annotations

import logging
import os
import types
import typing
from collections.abc import Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any, ClassVar, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator
from pydantic.fields import FieldInfo
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

from ._wire import EnvironmentFailure, errors_from_validation
from ._yamlconf import (
    Assignment,
    Level,
    LevelError,
    YamlError,
    assignments_from_env,
    assignments_from_flags,
    assignments_from_mapping,
    explain_unknown,
    format_path,
    load_yaml_file,
    merge_levels,
    to_plain,
)

__all__ = [
    "EnvSettings",
    "LogSettings",
    "PackageSettings",
    "SETTABLE",
    "default_artifacts_dir",
    "load_config",
]

#: The first segments of the fields a level can set (the constants ``package``, ``version`` and
#: ``env_prefix`` are fields of the class but no level sets them).
SETTABLE = frozenset({"device", "codec", "artifacts_dir", "artifact_sources", "log", "inference_args", "env"})

_MERGED: ContextVar[dict[str, Any] | None] = ContextVar("package_merged_levels", default=None)


@contextmanager
def _using(data: dict[str, Any]):
    token = _MERGED.set(data)
    try:
        yield
    finally:
        _MERGED.reset(token)


class _LevelSource(PydanticBaseSettingsSource):
    """The merged levels of the current :func:`_using` block, and nothing outside one."""

    def get_field_value(self, field: FieldInfo, field_name: str) -> tuple[Any, str, bool]:
        return None, field_name, False

    def __call__(self) -> dict[str, Any]:
        return dict(_MERGED.get() or {})


class LogSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", protected_namespaces=())

    level: Literal["debug", "info", "warning", "error"] = Field(
        default="info", description="The lowest level that is logged."
    )
    format: Literal["text", "json"] = Field(default="text", description="Log lines as text or as JSON.")


class EnvSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", protected_namespaces=())

    reject_unknown: bool = Field(
        default=True,
        description="A package variable that names no setting is an error (false: a warning).",
    )


def default_artifacts_dir(package: str, version: str, environ: Mapping[str, str] | None = None) -> Path:
    """``$XDG_CACHE_HOME/<pkg>/<version>`` (a relative ``XDG_CACHE_HOME`` is ignored)."""
    environ = os.environ if environ is None else environ
    base = environ.get("XDG_CACHE_HOME", "")
    root = Path(base) if base and Path(base).is_absolute() else Path.home() / ".cache"
    return root / package / version


log = logging.getLogger("servemi.package")


class PackageSettings(BaseSettings):
    """The settings every generated package has; the generated class adds the constants and
    ``inference_args``."""

    model_config = SettingsConfigDict(extra="forbid", protected_namespaces=(), validate_assignment=True)

    #: The first segments of the names a level can set; a class that adds settings (the REST
    #: server's) names its own.
    settable: ClassVar[frozenset[str]] = SETTABLE

    @classmethod
    def from_env(cls, **fields: Any) -> Self:
        """The config from the config files and the ``<PREFIX>__…`` variables, with ``fields``
        above them; an unknown variable fails (R-FUNC-CFG-008)."""
        config, warnings = load_config(cls, fields=fields)
        for warning in warnings:
            log.warning(warning)
        return config

    package: str = ""
    version: str = ""
    env_prefix: str = ""

    device: str = Field(default="cpu", description="The device the model runs on (cpu in the MVP).")
    codec: Literal["json"] = Field(default="json", description="The wire codec of the text forms.")
    artifacts_dir: Path = Field(
        default=Path(),
        description="Where the artifacts are.",
        json_schema_extra={"default_text": "$XDG_CACHE_HOME/<package>/<version>"},
    )
    artifact_sources: list[str] = Field(
        default_factory=list,
        description="URL prefixes tried before an artifact's own source when it is fetched.",
    )
    log: LogSettings = Field(default_factory=LogSettings)
    env: EnvSettings = Field(default_factory=EnvSettings)

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return (init_settings, _LevelSource(settings_cls))

    @field_validator("device")
    @classmethod
    def _cpu_only(cls, value: str) -> str:
        if value == "cpu":
            return value
        if value == "cuda" or value.startswith("cuda:"):
            raise ValueError("device class 'cuda' arrives in P3")
        raise ValueError(f"unknown device class '{value}' (expected cpu)")

    @model_validator(mode="after")
    def _default_artifacts_dir(self) -> PackageSettings:
        if self.artifacts_dir == Path():
            object.__setattr__(self, "artifacts_dir", default_artifacts_dir(self.package, self.version))
        return self


# -- which names are fields -----------------------------------------------------------------


def _members(annotation: Any) -> list[Any]:
    origin = typing.get_origin(annotation)
    if origin is typing.Annotated:
        return _members(typing.get_args(annotation)[0])
    if origin in (typing.Union, types.UnionType):
        return [m for arg in typing.get_args(annotation) for m in _members(arg)]
    return [annotation]


def _model_of(annotation: Any) -> type[BaseModel] | None:
    return next((m for m in _members(annotation) if isinstance(m, type) and issubclass(m, BaseModel)), None)


def _is_text(annotation: Any) -> bool:
    for member in _members(annotation):
        if member in (str, Path):
            return True
        if typing.get_origin(member) is Literal and all(isinstance(a, str) for a in typing.get_args(member)):
            return True
    return False


def _walk(cls: type[BaseModel], path: Sequence[str | int]) -> Any | None:
    """The annotation at ``path`` below ``cls``, or None when no such field exists."""
    model: type[BaseModel] | None = cls
    annotation: Any = None
    for part in path:
        if isinstance(part, int):
            args = [
                a for m in _members(annotation) if typing.get_origin(m) is list for a in typing.get_args(m)
            ]
            if not args:
                return None
            annotation, model = args[0], _model_of(args[0])
            continue
        if model is None or part not in model.model_fields:
            return None
        annotation = model.model_fields[part].annotation
        model = _model_of(annotation)
    return annotation


def _string_mode(cls: type[BaseModel]):
    def mode(path: Sequence[str | int]) -> str | None:
        annotation = _walk(cls, path)
        return "raw" if annotation is not None and _is_text(annotation) else None

    return mode


def _problem(cls: type[BaseModel], item: Assignment) -> str | None:
    """Why this assignment names no setting, or None when it does."""
    path = item.path
    first = path[0] if isinstance(path[0], str) else None
    if first == "inference_args" and len(path) > 1 and path[1] == "device":
        text = "no field `inference_args.device`; set `device` (R-INT-011)"
    elif first in cls.settable and _walk(cls, path) is not None:
        return None
    else:
        hint = explain_unknown(path, "runtime")
        text = f"no field `{format_path(path)}`"
        if hint != "unknown field":
            text += "; " + hint.removeprefix("unknown field: ")
    kind, _, detail = item.origin.partition(":")
    if kind == "env":
        return f"unknown environment variable {detail} ({text})"
    if kind == "flag":
        return f"unknown flag {detail} ({text})"
    return f"{detail}: {text}" if detail else text


# -- loading -----------------------------------------------------------------------------------


def _file_level(path: Path, *, required: bool) -> Level | None:
    if not path.is_file():
        if required:
            raise EnvironmentFailure(f"{path}: no such config file")
        return None
    try:
        data = load_yaml_file(path)
    except (YamlError, OSError) as error:
        raise EnvironmentFailure(f"{path}: {error}") from None
    if data is None:
        return None
    if not isinstance(data, dict):
        raise EnvironmentFailure(f"{path}: a config file is a mapping of settings")
    return Level(f"file {path}", assignments_from_mapping(to_plain(data), f"file:{path}"))


def auto_files(package: str, environ: Mapping[str, str]) -> list[Path]:
    base = environ.get("XDG_CONFIG_HOME", "")
    user = Path(base) if base and Path(base).is_absolute() else Path.home() / ".config"
    return [Path("/etc") / package / "config.yaml", user / package / "config.yaml"]


def load_config(
    cls: type[PackageSettings],
    *,
    environ: Mapping[str, str] | None = None,
    config_files: Sequence[Path | str] = (),
    flags: Sequence[tuple[str, str]] = (),
    read_files: bool = True,
    read_env: bool = True,
    fields: Mapping[str, Any] | None = None,
) -> tuple[PackageSettings, list[str]]:
    """The settings from every level, and the warnings (unknown variables with ``reject_unknown``
    false). Fails with :class:`EnvironmentFailure` naming every problem (exit 4)."""
    environ = os.environ if environ is None else environ
    package = cls.model_fields["package"].default
    version = cls.model_fields["version"].default
    prefix = cls.model_fields["env_prefix"].default
    mode = _string_mode(cls)
    levels: list[Level] = [
        Level(
            "defaults",
            assignments_from_mapping(
                {"artifacts_dir": str(default_artifacts_dir(package, version, environ))}, "default"
            ),
        )
    ]
    if read_files:
        levels.extend(
            level for p in auto_files(package, environ) if (level := _file_level(p, required=False))
        )
    soft: list[str] = []
    if read_env:
        try:
            env_items = assignments_from_env(environ, prefix, string_mode=mode)
        except LevelError as error:
            raise EnvironmentFailure(
                "; ".join(error.errors), [{"path": "", "message": m} for m in error.errors]
            ) from None
        kept = []
        for item in env_items:
            message = _problem(cls, item)
            if message:
                soft.append(message)
            else:
                kept.append(item)
        levels.append(Level("environment", kept))
    for path in config_files:
        level = _file_level(Path(path), required=True)
        if level:
            levels.append(level)
    try:
        flag_items = assignments_from_flags(list(flags), string_mode=mode)
    except LevelError as error:
        raise EnvironmentFailure(
            "; ".join(error.errors), [{"path": "", "message": m} for m in error.errors]
        ) from None
    levels.append(Level("flags", flag_items))
    hard = [m for level in levels[1:] for item in level.assignments if (m := _problem(cls, item))]
    if hard:
        raise EnvironmentFailure("; ".join(hard), [{"path": "", "message": m} for m in hard])
    try:
        merged = merge_levels(levels)
    except LevelError as error:
        raise EnvironmentFailure(
            "; ".join(error.errors), [{"path": "", "message": m} for m in error.errors]
        ) from None
    try:
        with _using(merged.data):
            config = cls(**(fields or {}))
    except ValidationError as error:
        errors = errors_from_validation(error)
        text = "; ".join(f"{e['path']}: {e['message']}" if e["path"] else e["message"] for e in errors)
        raise EnvironmentFailure(f"invalid configuration: {text}", errors) from None
    warnings: list[str] = []
    if soft:
        if config.env.reject_unknown:
            raise EnvironmentFailure("; ".join(soft), [{"path": "", "message": m} for m in soft])
        warnings.extend(soft)
    return config, warnings
