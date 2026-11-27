"""The Python packager (MVP-V-007, MVP-V-008): a spec and a package config become a Python package."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, ClassVar

from packaging.specifiers import SpecifierSet
from pydantic import BaseModel

from servemi.errors import EXIT_ENVIRONMENT, ServemiError
from servemi.interfaces import LockRequest, Sidecars, TestOutcome
from servemi.package_config import PythonConfig
from servemi.packaging.uv import run_uv
from servemi_package_python.generate import EPOCH_FIXED, all_dependencies, generate_source, source_hash
from servemi_spec import Spec
from servemi_spec.models import lowest_patch_admitted

__all__ = ["PACKAGER", "PythonPackager", "source_hash"]


class PythonPackager:
    name: ClassVar[str] = "python"
    distribution: ClassVar[str] = "servemi-package-python"
    config_model: ClassVar[type[BaseModel]] = PythonConfig

    def config_defaults(self, spec: Spec) -> dict[tuple[str | int, ...], Any]:
        return {}

    def lock_requests(self, spec: Spec, config: PythonConfig) -> list[LockRequest]:
        python = lowest_patch_admitted(SpecifierSet(spec.environment.python), config.target.python)
        return [LockRequest("pylock.toml", tuple(all_dependencies(spec)), python, spec.environment.index)]

    def generate(
        self,
        spec: Spec,
        workspace: Path,
        config: PythonConfig,
        locks: dict[str, Path],
        sidecars: Sidecars,
        out: Path,
    ) -> None:
        generate_source(spec, workspace, config, locks, sidecars, out)

    def assemble(self, src: Path, dist: Path) -> list[Path]:
        """``uv build --wheel`` of ``src``: reproducible, with the earliest file time a wheel can hold."""
        env = {**os.environ, "SOURCE_DATE_EPOCH": EPOCH_FIXED}
        run_uv(["build", "--wheel", "--out-dir", str(dist), "--no-progress", str(src)], env=env)
        (dist / ".gitignore").unlink(missing_ok=True)  # uv writes one; a run has its own
        built = sorted(dist.glob("*.whl"))
        if not built:
            raise ServemiError("uv build produced no wheel", exit_code=EXIT_ENVIRONMENT)
        return built

    def test(self, distributable: Path, run: Path, *, artifact_cache: Path | None = None) -> TestOutcome:
        from servemi_package_python.testing import check_wheel

        if distributable.suffix != ".whl":
            return TestOutcome("not-tested", f"the python packager tests wheels, not {distributable.name}")
        return check_wheel(distributable, run, artifact_cache=artifact_cache)


PACKAGER = PythonPackager
