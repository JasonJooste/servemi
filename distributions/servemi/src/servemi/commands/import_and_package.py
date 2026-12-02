"""``servemi import-and-package <source> <ref> --packager <p>`` (R-FUNC-PKG-018, vision D-045)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field
from pydantic_settings import CliPositionalArg, CliSuppress, SettingsConfigDict

from servemi_spec.yamlconf import Level


class ImportAndPackageOptions(BaseModel):
    """Import a model, package its spec and test the distributables: the three commands in a row."""

    model_config = SettingsConfigDict(
        cli_prog_name="servemi import-and-package",
        cli_kebab_case=True,
        cli_implicit_flags=True,
        cli_shortcuts={"interactive": "i"},
        extra="forbid",
    )

    source: CliSuppress[str] = Field("", description="The importer, named before the options.")
    ref: CliPositionalArg[str] = Field(description="What to import: a directory, an MLflow URI.")
    packager: CliSuppress[str] = Field("", description="The packager, named before the options.")
    config: list[Path] = Field(
        default_factory=list, description="An import config file; repeatable, later files win."
    )
    package_config: list[Path] = Field(
        default_factory=list, description="A package config file; repeatable, later files win."
    )
    lock: list[Path] = Field(default_factory=list, description="A pylock.toml to use, if its inputs match.")
    interactive: bool = Field(False, description="Prompt for what is missing (arrives in P3).")


def run(options: ImportAndPackageOptions, levels: Any) -> int:
    from servemi.importing.pipeline import ImportRequest, run_import
    from servemi.packaging.pipeline import PackageRequest, run_package
    from servemi.packaging.testing import TestRequest, run_package_test

    assert levels.config is not None
    imported = ImportRequest(
        source=options.source,
        ref=options.ref,
        config=options.config,
        spec_flags=levels.flags.get("spec", Level("flags")),
        importer_flags=levels.flags.get("importer", Level("flags")),
        spec_files=levels.files.get("spec", []),
        importer_files=levels.files.get("importer", []),
        servemi_config=levels.config,
        environ=os.environ,
    )
    code = run_import(imported)
    if code != 0:
        return code
    packaged = PackageRequest(
        spec=imported.outcome["workspace"],
        packager=options.packager,
        package_config=options.package_config,
        lock=options.lock,
        flags=levels.flags.get("package", Level("flags")),
        files=levels.files.get("package", []),
        config=levels.config,
        environ=os.environ,
    )
    code = run_package(packaged)
    if code != 0:
        return code
    code = 0
    for distributable in packaged.outcome["built"]:
        result = run_package_test(TestRequest(distributable=distributable, config=levels.config))
        code = code or result  # the first distributable that didn't pass decides the exit code
    return code
