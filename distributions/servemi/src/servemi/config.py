"""ServeMI's config (MVP-V-006): the one place each is defined, with its default and description.

Precedence, lowest to highest (R-FUNC-CFG-002): defaults, ``$XDG_CONFIG_HOME/servemi/config.yaml``,
``SERVEMI__<SETTING>`` environment variables, the config part of ``--config`` files, flags. The
docs' config reference is generated from the classes below (:func:`config_reference`).
"""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

from servemi.levels.source import level_sources

__all__ = [
    "ServemiConfig",
    "config_reference",
    "user_config_dir",
    "user_data_dir",
]


def _xdg(variable: str, fallback: str, environ: Mapping[str, str] | None = None) -> Path:
    environ = os.environ if environ is None else environ
    value = environ.get(variable)
    if value and os.path.isabs(value):  # the XDG spec: a relative path is invalid and ignored
        return Path(value)
    return Path(environ.get("HOME") or Path.home()) / fallback


def user_config_dir(environ: Mapping[str, str] | None = None) -> Path:
    """``$XDG_CONFIG_HOME/servemi`` (``~/.config/servemi``)."""
    return _xdg("XDG_CONFIG_HOME", ".config", environ) / "servemi"


def user_data_dir(environ: Mapping[str, str] | None = None) -> Path:
    """``$XDG_DATA_HOME/servemi`` (``~/.local/share/servemi``)."""
    return _xdg("XDG_DATA_HOME", ".local/share", environ) / "servemi"


def user_cache_dir(environ: Mapping[str, str] | None = None) -> Path:
    """``$XDG_CACHE_HOME/servemi`` (``~/.cache/servemi``)."""
    return _xdg("XDG_CACHE_HOME", ".cache", environ) / "servemi"


#: The commands, as ``servemi --help`` names them: each config field records which of them read it
#: (``json_schema_extra["read_by"]``), and each command's ``--help`` lists those (MVP-D-063).
COMMANDS = ("import", "package", "package test", "import-and-package", "spec validate")
_ALL = COMMANDS
_IMPORTS = ("import", "import-and-package")
_PACKAGES = ("package", "import-and-package")


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class LogConfig(_Section):
    level: Literal["debug", "info", "warning", "error"] = Field(
        "info", description="The least severe message logged.", json_schema_extra={"read_by": _ALL}
    )
    format: Literal["text", "json"] = Field(
        "text", description="Log lines as plain text or as JSON objects.", json_schema_extra={"read_by": _ALL}
    )


class ImportConfig(_Section):
    keep_failed_workspaces: int = Field(
        5,
        ge=0,
        description="How many failed spec workspaces `servemi import` keeps, oldest pruned first.",
        json_schema_extra={"read_by": _IMPORTS},
    )


class PackagingConfig(_Section):
    keep_failed_runs: int = Field(
        5,
        ge=0,
        description="How many failed package runs `servemi package` keeps, oldest pruned first.",
        json_schema_extra={"read_by": _PACKAGES},
    )


class EnvConfig(_Section):
    reject_unknown: bool = Field(
        True,
        description="Fail on a SERVEMI__ environment variable that matches no field; false only warns.",
        json_schema_extra={"read_by": _ALL},
    )


class ServemiConfig(BaseSettings):
    """Every setting of the ``servemi`` command line."""

    model_config = SettingsConfigDict(extra="forbid", validate_default=True, protected_namespaces=())

    log: LogConfig = Field(default_factory=LogConfig, description="Logging, to stderr.")
    specs_dir: Path = Field(
        Path("specs"),
        description="Where `servemi import` writes spec workspaces.",
        json_schema_extra={"default_text": "./specs", "read_by": _IMPORTS},
    )
    packages_dir: Path = Field(
        Path("packages"),
        description="Where `servemi package` writes package runs.",
        json_schema_extra={
            "default_text": "./packages",
            "read_by": ("import", *_PACKAGES),
        },  # `import` skips it when it copies the code
    )
    archive_dir: Path = Field(
        default_factory=lambda: user_data_dir() / "archive",
        description="The local archive `servemi package` targets by default.",
        json_schema_extra={"default_text": "$XDG_DATA_HOME/servemi/archive", "read_by": _PACKAGES},
    )
    cache_dir: Path = Field(
        default_factory=lambda: user_cache_dir(),
        description="ServeMI's cache; downloaded artifacts are kept in `<cache_dir>/artifacts/sha256/`.",
        json_schema_extra={
            "default_text": "$XDG_CACHE_HOME/servemi",
            "read_by": ("import", "package", "package test", "import-and-package"),
        },
    )
    import_: ImportConfig = Field(default_factory=ImportConfig, alias="import", description="Import.")
    packaging: PackagingConfig = Field(default_factory=PackagingConfig, description="Packaging.")
    env: EnvConfig = Field(default_factory=EnvConfig, description="Environment variables.")

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return level_sources(settings_cls, init_settings)


ENV_PREFIX = "SERVEMI"

#: Advanced config: they work like any other but are left out of ``--help`` (R-FUNC-CFG-008).
HIDDEN_FROM_HELP = frozenset({"env.reject_unknown"})

Row = tuple[str, str, str, str, str]  # path, type, default, environment variable, description


def _type_text(annotation: Any) -> str:
    if getattr(annotation, "__origin__", None) is Literal:
        return " \\| ".join(f"`{value}`" for value in annotation.__args__)
    if getattr(annotation, "__origin__", None) is list and annotation.__args__:
        return f"list of {_type_text(annotation.__args__[0])}s"
    members = [m for m in getattr(annotation, "__args__", ()) if m is not type(None)]
    if members and getattr(annotation, "__origin__", None) is not Literal and len(members) == 1:
        return _type_text(members[0])
    if members and all(getattr(m, "__origin__", None) is Literal for m in members):
        return " \\| ".join(f"`{v}`" for m in members for v in m.__args__)
    name = getattr(annotation, "__name__", None) or str(annotation)
    return {"Path": "path", "bool": "boolean", "int": "integer", "str": "string"}.get(name, name)


def _default_text(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if value is None:
        return "null"
    return str(value)


def setting_rows(model: type[BaseModel], env_prefix: str = ENV_PREFIX) -> list[Row]:
    """One row per leaf setting of ``model``."""
    rows: list[Row] = []

    def walk(model: type[BaseModel], prefix: tuple[str, ...]) -> None:
        for name, info in model.model_fields.items():
            path = (*prefix, info.alias or name)
            annotation = info.annotation
            if isinstance(annotation, type) and issubclass(annotation, BaseModel):
                walk(annotation, path)
                continue
            extra = info.json_schema_extra if isinstance(info.json_schema_extra, dict) else {}
            default = str(
                extra.get("default_text") or _default_text(info.get_default(call_default_factory=True))
            )
            env = "__".join([env_prefix, *(part.upper() for part in path)])
            rows.append((".".join(path), _type_text(annotation), default, env, info.description or ""))

    walk(model, ())
    return rows


def _read_by() -> dict[str, frozenset[str]]:
    """Each leaf field of ServeMI's config and the commands that read it."""
    found: dict[str, frozenset[str]] = {}

    def walk(model: type[BaseModel], prefix: tuple[str, ...]) -> None:
        for name, info in model.model_fields.items():
            path = (*prefix, info.alias or name)
            if isinstance(info.annotation, type) and issubclass(info.annotation, BaseModel):
                walk(info.annotation, path)
                continue
            extra = info.json_schema_extra if isinstance(info.json_schema_extra, dict) else {}
            found[".".join(path)] = frozenset(extra.get("read_by", ()))  # type: ignore[arg-type]

    walk(ServemiConfig, ())
    return found


#: path -> the commands that read it
READ_BY = _read_by()


def help_text(command: str | None = None) -> str:
    """ServeMI's config as flags, as they appear at the end of a command's ``--help``: the fields
    that command reads (all of them when no command is named). The others are still accepted."""
    lines = ["", "ServeMI config (also SERVEMI__<SETTING> variables and ~/.config/servemi/config.yaml):"]
    for path, kind, default, _, description in setting_rows(ServemiConfig):
        if path in HIDDEN_FROM_HELP or (command is not None and command not in READ_BY[path]):
            continue
        value = "{" + kind.replace("`", "").replace(" \\| ", ",") + "}" if "`" in kind else kind.upper()
        lines.append(f"  --{path.replace('_', '-')} {value}")
        lines.append(f"      {description} (default: {default})")
    return "\n".join(lines) + "\n"


def config_reference() -> str:
    """The config reference page (R-FUNC-CFG-001): ServeMI's config, then each importer's."""
    from servemi.importer_config import IMPORTER_CONFIG

    header = [
        "| Setting | Type | Default | Environment variable | Description |",
        "|---------|------|---------|----------------------|-------------|",
    ]

    def table(rows: list[Row]) -> list[str]:
        return header + [f"| `{a}` | {b} | `{c}` | `{d}` | {e} |" for a, b, c, d, e in rows]

    lines = ["## ServeMI config", "", *table(setting_rows(ServemiConfig))]
    for name, model in IMPORTER_CONFIG.items():
        rows = [
            (f"importer.{a}", b, c, d, e) for a, b, c, d, e in setting_rows(model, f"{ENV_PREFIX}__IMPORTER")
        ]
        lines += ["", f"## Importer config: `{name}`", "", *table(rows)]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":  # python -m servemi.config: print the reference page
    sys.stdout.write(config_reference())
