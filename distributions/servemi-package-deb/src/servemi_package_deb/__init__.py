"""The Debian packager (MVP-V-014): the Python package, its wheel, and a deb that installs it."""

from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar

from pydantic import BaseModel

from servemi.interfaces import Sidecars, TestOutcome
from servemi.package_config import DebConfig
from servemi_package_deb.tree import build_deb, write_tree
from servemi_package_python import PythonPackager
from servemi_spec import Spec

__all__ = ["DebPackager", "PACKAGER"]


class DebPackager(PythonPackager):
    name: ClassVar[str] = "deb"
    distribution: ClassVar[str] = "servemi-package-deb"
    config_model: ClassVar[type[BaseModel]] = DebConfig

    def generate(
        self,
        spec: Spec,
        workspace: Path,
        config: DebConfig,
        locks: dict[str, Path],
        sidecars: Sidecars,
        out: Path,
    ) -> None:
        super().generate(spec, workspace, config, locks, sidecars, out)
        write_tree(
            out / "deb",
            config=config,
            lock=locks["pylock.toml"],
            readme=out / "README.md",
            description=spec.metadata.description,
            license=spec.metadata.license,
            authors=[a.name for a in spec.metadata.authors],
            source=spec.metadata.source,
            python=config.target.python,
        )

    def assemble(self, src: Path, dist: Path) -> list[Path]:
        wheels = super().assemble(src, dist)
        return [*wheels, build_deb(src / "deb", dist)]

    def test(self, distributable: Path, run: Path, *, artifact_cache: Path | None = None) -> TestOutcome:
        if distributable.suffix == ".deb":
            from servemi_package_deb.testing import check_deb

            return check_deb(distributable, run, artifact_cache=artifact_cache)
        return super().test(distributable, run, artifact_cache=artifact_cache)


PACKAGER: Any = DebPackager
