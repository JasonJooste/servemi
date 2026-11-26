"""Checking a spec workspace on disk: what ``servemi spec validate`` and ``servemi package`` run.

A spec workspace (MVP-V-005) holds ``spec.yaml``, ``code/``, ``bundled/`` and ``examples/``. The
spec is valid when it validates, its integrity block matches, and every bundled and example file
is there with the checksum the spec records.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from servemi_spec._runtime.yamlconf import YamlError, load_yaml, to_plain
from servemi_spec.errors import SpecError
from servemi_spec.integrity import check_integrity, sha256_file
from servemi_spec.models import BUNDLED_FILE_MAX, BUNDLED_TOTAL_MAX, FileArtifact, Spec, is_file_ref
from servemi_spec.serialise import validate_spec_data

__all__ = ["BUNDLED_HINT", "SPEC_FILE", "check_workspace", "example_files"]

SPEC_FILE = "spec.yaml"
BUNDLED_HINT = "use a smaller input (crop, downscale, or random data of the minimum shape)"


def example_files(spec: Spec) -> list[tuple[str, str]]:
    """``(relative path, sha256)`` of every example file the spec refers to, in spec order."""
    files: list[tuple[str, str]] = []
    for example in spec.examples:
        values = list(example.request.inputs.values())
        if example.response is not None:
            values.extend(example.response.outputs.values())
        files.extend((value["file"], value["sha256"]) for value in values if is_file_ref(value))
    return files


def check_workspace(workspace: Path) -> tuple[Spec | None, list[str]]:
    """Validate ``workspace/spec.yaml`` and everything it records. Returns the spec (None when it
    doesn't validate) and one line per problem; no problems means the workspace is sound."""
    path = workspace / SPEC_FILE
    if not path.is_file():
        return None, [f"{path}: no such file"]
    try:
        data: Any = to_plain(load_yaml(path.read_bytes(), source=str(path)))
    except YamlError as error:
        return None, [str(error)]
    try:
        spec = validate_spec_data(data)
    except SpecError as error:
        return None, error.errors

    problems = check_integrity(data, workspace / spec.model.code.dir)
    total = 0
    for name, artifact in spec.artifacts.items():
        if isinstance(artifact, FileArtifact) and artifact.source == "bundled":
            assert artifact.path is not None
            total += _check_file(
                workspace / "bundled" / artifact.path,
                f"artifacts.{name}",
                f"bundled/{artifact.path}",
                artifact.sha256,
                problems,
                expected_size=artifact.size,
            )
    for file, digest in example_files(spec):
        total += _check_file(workspace / file, "examples", file, digest, problems)
    if total > BUNDLED_TOTAL_MAX:
        problems.append(
            f"artifacts: bundled and example files total {total} bytes "
            f"(expected at most {BUNDLED_TOTAL_MAX // 2**20} MiB in all); {BUNDLED_HINT}"
        )
    return spec, problems


def _check_file(
    path: Path,
    where: str,
    shown: str,
    digest: str,
    problems: list[str],
    *,
    expected_size: int | None = None,
) -> int:
    if not path.is_file():
        problems.append(f"{where}: {shown} is missing")
        return 0
    size = path.stat().st_size
    if size > BUNDLED_FILE_MAX:
        problems.append(
            f"{where}: {shown} is {size} bytes "
            f"(expected at most {BUNDLED_FILE_MAX // 2**20} MiB); {BUNDLED_HINT}"
        )
    if expected_size is not None and size != expected_size:
        problems.append(f"{where}: {shown} is {size} bytes but the spec says {expected_size}")
    if sha256_file(path) != digest:
        problems.append(f"{where}: {shown} doesn't match its sha256 in the spec")
    return size
