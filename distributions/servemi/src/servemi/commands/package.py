"""``servemi package <spec> --packager <p>`` (R-INT-001, R-FUNC-PKG-020, MVP-V-007)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field
from pydantic_settings import CliPositionalArg, SettingsConfigDict

from servemi_spec._runtime.yamlconf import Level


class PackageOptions(BaseModel):
    """Package a spec: config, lock, generate and assemble, into a new package run."""

    model_config = SettingsConfigDict(cli_prog_name="servemi package", cli_kebab_case=True, extra="forbid")

    spec: CliPositionalArg[Path] = Field(
        description="The spec.yaml of a spec workspace, or the workspace itself."
    )
    packager: str = Field(description="The packager: python, deb or rest.")
    package_config: list[Path] = Field(
        default_factory=list, description="A package config file; repeatable, later files win."
    )
    lock: list[Path] = Field(default_factory=list, description="A pylock.toml to use, if its inputs match.")


def run(options: PackageOptions, levels: Any) -> int:
    from servemi.packaging.pipeline import PackageRequest, run_package

    assert levels.settings is not None
    return run_package(
        PackageRequest(
            spec=options.spec,
            packager=options.packager,
            package_config=options.package_config,
            lock=options.lock,
            flags=levels.flags.get("package", Level("flags")),
            files=levels.files.get("package", []),
            settings=levels.settings,
            environ=os.environ,
        )
    )
