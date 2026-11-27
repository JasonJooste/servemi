"""``servemi package test``: test one distributable and record the result (MVP-V-011, D-036)."""

from __future__ import annotations

import hashlib
import platform
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from servemi.config.documents import check_package_config_integrity
from servemi.errors import EXIT_ENVIRONMENT, EXIT_INVALID, EXIT_MODEL, ServemiError
from servemi.packagers import load_packager
from servemi.packaging.config_stage import now_utc
from servemi.packaging.uv import uv_version
from servemi.settings import ServemiSettings
from servemi_spec._runtime.yamlconf import dump_yaml, load_yaml_file, to_plain

__all__ = ["RESULT_FILE", "TestRequest", "record_result", "run_package_test"]

RESULT_FILE = "test-result.yaml"
EXIT_FOR = {"passed": 0, "failed": EXIT_MODEL, "not-tested": EXIT_ENVIRONMENT}


@dataclass
class TestRequest:
    __test__ = False  # not a pytest class

    distributable: Path
    settings: ServemiSettings
    stdout: Any = field(default_factory=lambda: sys.stdout)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def locate_run(distributable: Path) -> Path:
    """The package run a distributable belongs to: ``<run>/dist/<file>``."""
    if not distributable.is_file():
        raise ServemiError(f"{distributable}: no such distributable", exit_code=EXIT_INVALID)
    run = distributable.resolve().parent.parent
    if distributable.resolve().parent.name != "dist" or not (run / "package-config.yaml").is_file():
        raise ServemiError(
            f"{distributable}: not in the dist/ of a package run (no package-config.yaml beside it)",
            exit_code=EXIT_INVALID,
        )
    return run


def check_run_config(run: Path) -> Mapping[str, Any]:
    """The run's package config must still match its integrity block (R-FUNC-CFG-004)."""
    path = run / "package-config.yaml"
    try:
        data = to_plain(load_yaml_file(path))
    except Exception as error:  # noqa: BLE001 - a malformed file is bad input
        raise ServemiError(f"{path}: {error}", exit_code=EXIT_INVALID) from None
    problems = check_package_config_integrity(path, data)
    if problems:
        raise ServemiError(problems, exit_code=EXIT_INVALID)
    return data


def record_result(run: Path, entry: Mapping[str, Any]) -> None:
    """Write ``test-result.yaml``: a new test replaces the entry for the same file."""
    path = run / RESULT_FILE
    results: list[dict[str, Any]] = []
    if path.is_file():
        try:
            results = list(to_plain(load_yaml_file(path)).get("results") or [])
        except Exception:  # noqa: BLE001 - an unreadable old result is replaced
            results = []
    results = [r for r in results if r.get("distributable") != entry["distributable"]]
    results.append(dict(entry))
    path.write_text(dump_yaml({"results": results}), encoding="utf-8")


def run_package_test(request: TestRequest) -> int:
    run = locate_run(request.distributable)
    check_run_config(run)
    packager = load_packager(_packager_name(run))
    from servemi import __version__

    cache = request.settings.cache_dir
    outcome = packager.test(request.distributable.resolve(), run, artifact_cache=cache)
    entry = {
        "distributable": request.distributable.name,
        "sha256": _sha256(request.distributable),
        "status": outcome.status,
        "reason": outcome.reason,
        "tested_at": now_utc().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "servemi_version": __version__,
        "environment": {
            "python": platform.python_version(),
            "platform": f"{sys.platform}-{platform.machine()}".replace("linux-x86_64", "linux-x86_64"),
            "uv": _uv_version(),
        },
        "examples": [{"name": name, "status": status} for name, status in outcome.examples],
    }
    record_result(run, entry)
    out = request.stdout
    reason = f" ({outcome.reason})" if outcome.reason else ""
    out.write(f"{request.distributable.name}: {outcome.status}{reason}\n")
    for name, status in outcome.examples:
        out.write(f"  {status} {name}\n")
    if outcome.status != "passed" and outcome.output:
        sys.stderr.write(outcome.output.rstrip("\n") + "\n")
    return EXIT_FOR[outcome.status]


def _packager_name(run: Path) -> str:
    try:
        sidecar = to_plain(load_yaml_file(run / "package-config-provenance.yaml"))
        return str(sidecar["meta"]["packager"]["name"])
    except (OSError, KeyError, TypeError):
        return run.parent.name


def _uv_version() -> str:
    try:
        return uv_version()
    except ServemiError:
        return "unknown"
