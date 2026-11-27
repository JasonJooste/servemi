"""The pure-Python importer (``servemi import python <dir>``, MVP-D-009, MVP-D-010)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, ClassVar

from pydantic import BaseModel

from servemi.errors import ServemiError
from servemi.importer_settings import PythonImporterSettings
from servemi.importers.python.code import copy_code
from servemi.importers.python.extract import STEPS_MODULE, CallShape, extract
from servemi.importers.python.steps import render_steps
from servemi.interfaces import ArtifactCache, Extraction, Source
from servemi_spec import Spec

__all__ = ["IMPORTER", "PythonImporter"]


def _revision(root: Path) -> str | None:
    """``git:<sha>[-dirty]`` for a directory inside a git work tree, else None."""

    def git(*args: str) -> str | None:
        try:
            done = subprocess.run(
                ["git", "-C", str(root), *args], capture_output=True, text=True, timeout=10, check=False
            )
        except (OSError, subprocess.SubprocessError):
            return None
        return done.stdout.strip() if done.returncode == 0 else None

    sha = git("rev-parse", "HEAD")
    if not sha:
        return None
    dirty = git("status", "--porcelain", "--", ".")
    return f"git:{sha}{'-dirty' if dirty else ''}"


class PythonImporter:
    name: ClassVar[str] = "python"
    distribution: ClassVar[str] = "servemi"
    settings_model: ClassVar[type[BaseModel]] = PythonImporterSettings

    def download(self, ref: str, settings: BaseModel, cache: ArtifactCache) -> Source:
        root = Path(ref)
        if not root.is_dir():
            raise ServemiError(
                f"{ref}: not a directory (`servemi import python` takes the model's code directory)"
            )
        root = root.resolve()
        return Source(root=root, ref=ref, revision=_revision(root))

    def extract(self, source: Source, settings: BaseModel, given: dict[str, Any]) -> Extraction:
        return extract(source.root, settings, given, source.skip)

    def canonicalise(
        self, source: Source, settings: BaseModel, spec: Spec, code: Path, extraction: Extraction
    ) -> None:
        shape = extraction.state
        assert isinstance(shape, CallShape)
        try:
            copy_code(
                source.root, code, skip=source.skip, declared=source.declared, reserved=f"{STEPS_MODULE}.py"
            )
        except ValueError as error:
            raise ServemiError(str(error)) from None
        (code / f"{STEPS_MODULE}.py").write_text(render_steps(shape, spec), encoding="utf-8")

    def check(self, spec_data: dict[str, Any], extraction: Extraction) -> list[str]:
        """What the merged spec must satisfy that only the code knows: ``artifact_paths`` names
        equal the artifacts, exactly (R-FUNC-SPEC-010)."""
        shape = extraction.state
        if not isinstance(shape, CallShape) or shape.artifact_names is None:
            return []
        artifacts = spec_data.get("artifacts")
        if not isinstance(artifacts, dict):
            return []
        if "artifact_paths" not in shape.init_params and artifacts:
            return [
                f"artifacts: the spec lists {', '.join(artifacts)}, but the class's `__init__` doesn't take "
                "`artifact_paths`, so the model can't reach them: declare "
                "`__init__(self, artifact_paths, inference_args)` and load the files from `artifact_paths`"
            ]
        return [
            f"artifacts.{name}: the code's `artifact_paths` has no field `{name}` "
            f"(expected one of {', '.join(shape.artifact_names) or 'none'})"
            for name in artifacts
            if name not in shape.artifact_names
        ]


IMPORTER = PythonImporter
