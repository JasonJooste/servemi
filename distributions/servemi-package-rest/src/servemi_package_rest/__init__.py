"""The REST packager (MVP-V-015): the Debian packager's output, and a deb for the server."""

from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar

from pydantic import BaseModel

from servemi.interfaces import LockRequest, Sidecars, TestOutcome
from servemi.package_config import RestConfig
from servemi_package_deb import DebPackager
from servemi_package_rest.tree import build_deb, rest_dependencies, write_rest_tree
from servemi_spec import Spec

__all__ = ["PACKAGER", "RestPackager"]


class RestPackager(DebPackager):
    name: ClassVar[str] = "rest"
    distribution: ClassVar[str] = "servemi-package-rest"
    config_model: ClassVar[type[BaseModel]] = RestConfig

    def lock_requests(self, spec: Spec, config: RestConfig) -> list[LockRequest]:
        (model,) = super().lock_requests(spec, config)
        server = LockRequest("pylock.rest.toml", tuple(rest_dependencies(spec)), model.python, None)
        return [model, server]

    def generate(
        self,
        spec: Spec,
        workspace: Path,
        config: RestConfig,
        locks: dict[str, Path],
        sidecars: Sidecars,
        out: Path,
    ) -> None:
        super().generate(spec, workspace, config, locks, sidecars, out)
        write_rest_tree(
            out / "rest",
            spec=spec,
            config=config,
            lock=locks["pylock.rest.toml"],
            description=spec.metadata.description,
            license=spec.metadata.license,
            authors=[a.name for a in spec.metadata.authors],
            source=spec.metadata.source,
            python=config.target.python,
        )

    def assemble(self, src: Path, dist: Path) -> list[Path]:
        return [*super().assemble(src, dist), build_deb(src / "rest", dist)]

    def test(self, distributable: Path, run: Path, *, artifact_cache: Path | None = None) -> TestOutcome:
        if distributable.suffix == ".deb":
            from servemi_package_rest.testing import check_rest_deb, is_rest_deb

            if is_rest_deb(distributable, run):
                return check_rest_deb(distributable, run, artifact_cache=artifact_cache)
        return super().test(distributable, run, artifact_cache=artifact_cache)


PACKAGER: Any = RestPackager
