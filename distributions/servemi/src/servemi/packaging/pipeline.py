"""``servemi package``: the stages of MVP-V-007, in order.

check → run → config → lock → generate → assemble. A failed stage stops the run, leaves what it
wrote and exits 2 (bad inputs) or with the stage's own code; a run is successful when ``dist/`` is
complete (R-FUNC-PKG-020).
"""

from __future__ import annotations

import logging
import os
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from servemi.errors import EXIT_INVALID, ServemiError
from servemi.importing.suggested import is_suggested_config
from servemi.importing.workspace import create_run, prune_failed, set_latest
from servemi.interfaces import Sidecars
from servemi.packagers import load_packager
from servemi.packaging.config_stage import (
    build_config,
    config_text,
    now_utc,
    package_name_of,
    provenance_text,
)
from servemi.packaging.lock import earlier_locks, lock_stage
from servemi.settings import ServemiSettings
from servemi_spec import Spec, check_workspace, is_development_source
from servemi_spec.models import FileArtifact
from servemi_spec.workspace import SPEC_FILE
from servemi_spec.yamlconf import Level

log = logging.getLogger("servemi")

__all__ = [
    "CONFIG_FILE",
    "PROVENANCE_FILE",
    "SUGGESTED_FILE",
    "PackageRequest",
    "is_successful_run",
    "run_package",
    "workspace_of",
]

CONFIG_FILE = "package-config.yaml"
SUGGESTED_FILE = "suggested-package-config.yaml"
PROVENANCE_FILE = "package-config-provenance.yaml"
SPEC_SIDECAR = "spec-provenance.yaml"


@dataclass
class PackageRequest:
    """Everything the command line and the environment gave a package run."""

    spec: Path
    packager: str
    package_config: Sequence[Path]
    lock: Sequence[Path]
    flags: Level
    files: Sequence[Level]
    settings: ServemiSettings
    environ: Mapping[str, str]
    stdout: Any = field(default_factory=lambda: sys.stdout)
    outcome: dict[str, Any] = field(default_factory=dict)  # filled in: ``run`` and ``built``


def workspace_of(path: Path) -> Path:
    """The spec workspace a ``spec.yaml`` path (or a workspace directory) names."""
    return path if path.is_dir() else path.parent


def is_successful_run(run: Path) -> bool:
    dist = run / "dist"
    return dist.is_dir() and any(dist.iterdir())


def _display(path: Path) -> str:
    try:
        return os.path.relpath(path)
    except ValueError:
        return str(path)


def check_spec(path: Path) -> tuple[Path, Spec]:
    """Stage 1: the spec and everything it records must be sound (R-FUNC-PKG-001)."""
    if not path.exists():
        raise ServemiError(f"{path}: no such file or directory", exit_code=EXIT_INVALID)
    if not path.is_dir() and path.name != SPEC_FILE:
        raise ServemiError(f"{path}: a spec is a file named {SPEC_FILE}", exit_code=EXIT_INVALID)
    workspace = workspace_of(path)
    spec, problems = check_workspace(workspace)
    if problems or spec is None:
        hint = workspace / "suggested-config.yaml"
        if hint.is_file():
            problems = [*problems, f"see {_display(hint)}: fix it and re-import"]
        raise ServemiError(problems, exit_code=EXIT_INVALID)
    return workspace, spec


def _suggested_files(paths: Sequence[Path]) -> set[str]:
    found: set[str] = set()
    for path in paths:
        try:
            with path.open(encoding="utf-8") as stream:
                if is_suggested_config(stream.readline()):
                    found.add(f"file:{path}")
        except (OSError, UnicodeDecodeError):
            continue
    return found


def development_sources(spec: Spec) -> list[str]:
    """The artifacts (and files of groups) whose source is only fit for development (R-FUNC-SPEC-009)."""
    found = []
    for name, artifact in spec.artifacts.items():
        if isinstance(artifact, FileArtifact):
            if is_development_source(artifact.source):
                found.append(f"{name} ({artifact.source})")
        else:
            found += [
                f"{name}/{path} ({file.source})"
                for path, file in artifact.files.items()
                if is_development_source(file.source)
            ]
    return found


def run_package(request: PackageRequest) -> int:
    settings = request.settings
    workspace, spec = check_spec(request.spec)  # 1 check
    for found in development_sources(spec):
        log.warning(f"artifact {found} has a development source: the package is not fit to publish")
    packager = load_packager(request.packager)
    name = package_name_of(spec)

    now = now_utc()
    run = create_run(settings.packages_dir, name, packager.name, now=now)  # 2 run
    set_latest(run)
    try:
        return _run(request, packager, workspace, spec, name, run, now)
    finally:
        prune_failed(run.parent, settings.packaging.keep_failed_runs, is_successful_run)


def _run(
    request: PackageRequest, packager: Any, workspace: Path, spec: Spec, name: str, run: Path, now: Any
) -> int:
    assert spec.integrity is not None
    suggested = _suggested_files(request.package_config)
    references = [os.path.relpath(p, run) for p in request.package_config if f"file:{p}" not in suggested]
    # 3 config
    result = build_config(
        packager=packager.name,
        packager_defaults=packager.config_defaults(spec),
        spec=spec,
        spec_name=name,
        settings=request.settings,
        environ=request.environ,
        files=request.files,
        flags=request.flags,
        command=f"package --packager {packager.name}",
        config_files=references,
        suggested_files={origin.removeprefix("file:") for origin in suggested},
        now=now,
    )
    assert result.suggested is not None
    (run / SUGGESTED_FILE).write_text(result.suggested.text, encoding="utf-8")
    digest = None
    if result.ok:
        assert result.config is not None
        text, digest = config_text(result.config, packager.name)
        (run / CONFIG_FILE).write_text(text, encoding="utf-8")
    (run / PROVENANCE_FILE).write_text(
        provenance_text(
            packager=packager, spec_name=name, spec_integrity=spec.integrity.spec, digest=digest, now=now
        ),
        encoding="utf-8",
    )
    if not result.ok:
        lines: list[str] = []
        if result.gaps:
            from servemi_spec.yamlconf import format_path

            names = ", ".join(format_path(p) for p in result.gaps)
            count = len(result.gaps)
            lines.append(f"{count} package config field{'' if count == 1 else 's'} missing: {names}")
        lines.extend(result.problems)
        lines.append(
            f"wrote the suggested package config {_display(run / SUGGESTED_FILE)}; "
            "fix it and pass it back with --package-config"
        )
        raise ServemiError(lines, exit_code=EXIT_INVALID)
    config = result.config
    # 4 lock
    requests = packager.lock_requests(spec, config)
    locks = lock_stage(
        requests,
        run,
        earlier_locks(request.settings.packages_dir / name),
        list(request.lock),
        request.settings.cache_dir,
    )
    # 5 generate
    src = run / "src"
    sidecar = workspace / SPEC_SIDECAR
    packager.generate(spec, workspace, config, locks, Sidecars(sidecar, run / PROVENANCE_FILE), src)
    # 6 assemble
    dist = run / "dist"
    dist.mkdir()
    built = packager.assemble(src, dist)
    request.outcome.update(run=run, built=built)
    request.stdout.write(f"packaged {name} ({packager.name}) into {_display(run)}\n")
    for path in built:
        request.stdout.write(f"  {_display(path)}\n")
    return 0
