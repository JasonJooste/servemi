"""``servemi spec validate <spec.yaml>`` (R-INT-001, R-FUNC-IMP-013): exit 0 for a valid spec, 2 for an
invalid one, a missing or mismatched integrity block, or a changed file."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field
from pydantic_settings import CliPositionalArg, SettingsConfigDict

from servemi.errors import EXIT_INVALID, ServemiError
from servemi_spec import check_workspace
from servemi_spec.workspace import SPEC_FILE


class SpecValidateOptions(BaseModel):
    """Check a spec and the workspace it sits in."""

    model_config = SettingsConfigDict(
        cli_prog_name="servemi spec validate", cli_kebab_case=True, extra="forbid"
    )

    spec: CliPositionalArg[Path] = Field(description="The spec.yaml of a workspace, or the workspace itself.")


def workspace_of(path: Path) -> Path:
    """The workspace a ``spec.yaml`` path (or a workspace directory) names."""
    return path if path.is_dir() else path.parent


def problems_of(path: Path) -> list[str]:
    """What is wrong with the spec at ``path``: its fields, integrity, bundled and example files."""
    if not path.is_dir() and path.name != SPEC_FILE:
        return [f"{path}: a spec is a file named {SPEC_FILE}"]
    _, problems = check_workspace(workspace_of(path))
    return problems


def run(options: SpecValidateOptions, levels: Any) -> int:
    problems = problems_of(options.spec)
    if problems:
        raise ServemiError(problems, exit_code=EXIT_INVALID)
    sys.stdout.write(f"{options.spec}: valid\n")
    return 0
