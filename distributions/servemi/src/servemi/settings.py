"""ServeMI's settings (MVP-V-006): the one place each is defined, with its default and description.

Precedence, lowest to highest (R-FUNC-CFG-002): defaults, ``$XDG_CONFIG_HOME/servemi/config.yaml``,
``SERVEMI__<SETTING>`` environment variables, the settings part of ``--config`` files, flags. The
docs' settings reference is generated from the classes below (:func:`settings_reference`).
"""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

from servemi.config.source import level_sources

__all__ = [
    "ServemiSettings",
    "settings_reference",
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


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class LogSettings(_Section):
    level: Literal["debug", "info", "warning", "error"] = Field(
        "info", description="The least severe message logged."
    )
    format: Literal["text", "json"] = Field("text", description="Log lines as plain text or as JSON objects.")


class ImportSettings(_Section):
    keep_failed_workspaces: int = Field(
        5, ge=0, description="How many failed spec workspaces `servemi import` keeps, oldest pruned first."
    )


class PackagingSettings(_Section):
    keep_failed_runs: int = Field(
        5, ge=0, description="How many failed package runs `servemi package` keeps, oldest pruned first."
    )


class EnvSettings(_Section):
    reject_unknown: bool = Field(
        True,
        description="Fail on a SERVEMI__ environment variable that matches no field; false only warns.",
    )


class ServemiSettings(BaseSettings):
    """Every setting of the ``servemi`` command line."""

    model_config = SettingsConfigDict(extra="forbid", validate_default=True, protected_namespaces=())

    log: LogSettings = Field(default_factory=LogSettings, description="Logging, to stderr.")
    specs_dir: Path = Field(
        Path("specs"),
        description="Where `servemi import` writes spec workspaces.",
        json_schema_extra={"default_text": "./specs"},
    )
    packages_dir: Path = Field(
        Path("packages"),
        description="Where `servemi package` writes package runs.",
        json_schema_extra={"default_text": "./packages"},
    )
    archive_dir: Path = Field(
        default_factory=lambda: user_data_dir() / "archive",
        description="The local archive `servemi package` targets by default.",
        json_schema_extra={"default_text": "$XDG_DATA_HOME/servemi/archive"},
    )
    cache_dir: Path = Field(
        default_factory=lambda: user_cache_dir(),
        description="ServeMI's cache; downloaded artifacts are kept in `<cache_dir>/artifacts/sha256/`.",
        json_schema_extra={"default_text": "$XDG_CACHE_HOME/servemi"},
    )
    import_: ImportSettings = Field(default_factory=ImportSettings, alias="import", description="Import.")
    packaging: PackagingSettings = Field(default_factory=PackagingSettings, description="Packaging.")
    env: EnvSettings = Field(default_factory=EnvSettings, description="Environment variables.")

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

#: Advanced settings: they work like any other but are left out of ``--help`` (R-FUNC-CFG-008).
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


def help_text() -> str:
    """ServeMI's settings as flags, as they appear at the end of every command's ``--help``."""
    lines = ["", "ServeMI settings (also SERVEMI__<SETTING> variables and ~/.config/servemi/config.yaml):"]
    for path, kind, default, _, description in setting_rows(ServemiSettings):
        if path in HIDDEN_FROM_HELP:
            continue
        value = "{" + kind.replace("`", "").replace(" \\| ", ",") + "}" if "`" in kind else kind.upper()
        lines.append(f"  --{path.replace('_', '-')} {value}")
        lines.append(f"      {description} (default: {default})")
    return "\n".join(lines) + "\n"


def settings_reference() -> str:
    """The settings reference page (R-FUNC-CFG-001): ServeMI's settings, then each importer's."""
    from servemi.importer_settings import IMPORTER_SETTINGS

    header = [
        "| Setting | Type | Default | Environment variable | Description |",
        "|---------|------|---------|----------------------|-------------|",
    ]

    def table(rows: list[Row]) -> list[str]:
        return header + [f"| `{a}` | {b} | `{c}` | `{d}` | {e} |" for a, b, c, d, e in rows]

    lines = ["## ServeMI settings", "", *table(setting_rows(ServemiSettings))]
    for name, model in IMPORTER_SETTINGS.items():
        rows = [
            (f"importer.{a}", b, c, d, e) for a, b, c, d, e in setting_rows(model, f"{ENV_PREFIX}__IMPORTER")
        ]
        lines += ["", f"## Importer settings: `{name}`", "", *table(rows)]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":  # python -m servemi.settings: print the reference page
    sys.stdout.write(settings_reference())
