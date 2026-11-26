"""``servemi import <source> <ref>`` (MVP-V-005). The import pipeline itself arrives in feature 4."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field
from pydantic_settings import CliPositionalArg, SettingsConfigDict

from servemi.errors import EXIT_INTERNAL, EXIT_INVALID, ServemiError

NEEDS_TERMINAL = "--interactive needs a terminal; run without -i for an automatic import"
ARRIVES_IN_P3 = "interactive import arrives in P3"


class ImportOptions(BaseModel):
    """Import a model into a spec workspace."""

    model_config = SettingsConfigDict(
        cli_prog_name="servemi import",
        cli_kebab_case=True,
        cli_implicit_flags=True,
        cli_shortcuts={"interactive": "i"},
        extra="forbid",
    )

    source: CliPositionalArg[str] = Field(description="The importer: python or mlflow.")
    ref: CliPositionalArg[str] = Field(description="What to import: a directory, an MLflow URI.")
    config: list[Path] = Field(
        default_factory=list, description="A config file; repeatable, later files win."
    )
    interactive: bool = Field(False, description="Prompt for what is missing (arrives in P3).")


def stdin_is_terminal() -> bool:
    stream = sys.stdin
    try:
        return stream is not None and stream.isatty()
    except (ValueError, OSError):  # closed
        return False


def check_interactive(options: ImportOptions) -> None:
    """``-i`` fails before anything is written (R-INT-002, MVP-CON-4)."""
    if options.interactive:
        raise ServemiError(ARRIVES_IN_P3 if stdin_is_terminal() else NEEDS_TERMINAL, exit_code=EXIT_INVALID)


def check_interactive_args(args: list[str]) -> None:
    """``-i`` fails before anything else is read (R-INT-002): checked on the raw arguments."""
    flags = [arg for arg in args if arg in ("-i", "--interactive", "--no-interactive")]
    if flags and flags[-1] != "--no-interactive":
        raise ServemiError(ARRIVES_IN_P3 if stdin_is_terminal() else NEEDS_TERMINAL, exit_code=EXIT_INVALID)


def importer_help(source: str | None) -> str:
    """The importer's settings, as flags, for ``servemi import <source> --help`` (every importer's,
    each labelled, when no known source is named)."""
    from servemi.importer_settings import IMPORTER_SETTINGS
    from servemi.settings import setting_rows

    chosen = {source: IMPORTER_SETTINGS[source]} if source in IMPORTER_SETTINGS else IMPORTER_SETTINGS
    what = f"the {source} importer" if source in IMPORTER_SETTINGS else "each importer"
    lines = ["", f"Settings of {what} (also an `importer:` section, SERVEMI__IMPORTER__<SETTING>):"]
    for name, model in chosen.items():
        for path, kind, default, _, description in setting_rows(model):
            value = "{" + kind.replace("`", "").replace(" \\| ", ",") + "}" if "`" in kind else kind.upper()
            lines.append(f"  --importer.{path.replace('_', '-')} {value}")
            lines.append(f"      {name}: {description} (default: {default})")
    return "\n".join(lines) + "\n"


def run(options: ImportOptions, levels: Any) -> int:
    raise ServemiError("the import pipeline is not built yet (feature 4)", exit_code=EXIT_INTERNAL)
