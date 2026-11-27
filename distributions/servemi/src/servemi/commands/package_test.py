"""``servemi package test <distributable>`` (R-FUNC-PKG-016, MVP-V-011)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field
from pydantic_settings import CliPositionalArg, SettingsConfigDict


class PackageTestOptions(BaseModel):
    """Test a distributable: a clean environment from the lock, `fetch`, the package's own `test`."""

    model_config = SettingsConfigDict(
        cli_prog_name="servemi package test", cli_kebab_case=True, extra="forbid"
    )

    distributable: CliPositionalArg[Path] = Field(
        description="A file in the dist/ of a package run, e.g. packages/<name>/python/latest/dist/<pkg>.whl."
    )


def run(options: PackageTestOptions, levels: Any) -> int:
    from servemi.packaging.testing import TestRequest, run_package_test

    assert levels.settings is not None
    return run_package_test(TestRequest(distributable=options.distributable, settings=levels.settings))
