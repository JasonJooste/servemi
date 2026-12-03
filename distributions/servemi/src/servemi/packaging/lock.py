"""The lock stage (MVP-V-007, MVP-D-019, MVP-D-066): one ``pylock.toml`` per resolution, by inputs.

The inputs hash is the sha256 of the RFC 8785 canonical JSON of ``{dependencies, python, index,
platform}``, plus ``local_wheels`` while ServeMI's own distributions are built from a checkout
(MVP-D-053). A lock is reused, whatever run it came from, when its hash matches; ``--lock`` names one
the user keeps. ServeMI appends a ``[tool.servemi]`` table to what uv writes; the uv version is not
an input.
"""

from __future__ import annotations

import hashlib
import logging
import tempfile
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import rfc8785
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from servemi.errors import EXIT_INVALID, ServemiError
from servemi.interfaces import LockRequest
from servemi.packaging.local_wheels import local_sources_digest, local_wheels, needs_local_wheels
from servemi.packaging.uv import run_uv
from servemi_spec.models import INDEX_TABLE

log = logging.getLogger("servemi")

__all__ = [
    "accelerator_packages",
    "inputs_hash",
    "lock_inputs",
    "lock_project",
    "lock_request_inputs",
    "lock_stage",
    "resolve",
]


def inputs_hash(inputs: dict[str, Any]) -> str:
    return hashlib.sha256(rfc8785.dumps(inputs)).hexdigest()


def lock_inputs(path: Path) -> tuple[str, dict[str, Any]] | None:
    """``(inputs_hash, inputs)`` recorded in a lock, or None when it has no ``[tool.servemi]`` table."""
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError):
        return None
    table = data.get("tool", {}).get("servemi")
    if not isinstance(table, dict) or "inputs_hash" not in table or not isinstance(table.get("inputs"), dict):
        return None
    inputs = dict(table["inputs"])
    inputs.setdefault("index", None)
    if str(table["inputs_hash"]) != inputs_hash(inputs):
        return None  # edited by hand: the hash no longer says what the inputs are
    return str(table["inputs_hash"]), inputs


def _toml_string(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def lock_request_inputs(request: LockRequest, local: str | None = None) -> dict[str, Any]:
    """The request's resolution inputs, plus ``local_wheels`` (the hash of the source trees its local
    wheels are built from) when ServeMI's own distributions come from a checkout (MVP-D-053)."""
    inputs = request.inputs()
    if local is not None:
        inputs["local_wheels"] = local
    return inputs


def _table(request: LockRequest, digest: str, local: str | None = None) -> str:
    inputs = lock_request_inputs(request, local)
    lines = ["", "[tool.servemi]", f"inputs_hash = {_toml_string(digest)}", "", "[tool.servemi.inputs]"]
    lines.append("dependencies = [" + ", ".join(_toml_string(d) for d in inputs["dependencies"]) + "]")
    lines.append(f"python = {_toml_string(inputs['python'])}")
    if inputs["index"] is not None:  # TOML has no null: a missing index is no index
        lines.append(f"index = {_toml_string(inputs['index'])}")
    lines.append(f"platform = {_toml_string(inputs['platform'])}")
    if local is not None:
        lines.append(f"local_wheels = {_toml_string(local)}")
    return "\n".join(lines) + "\n"


def accelerator_packages(dependencies: Sequence[str]) -> list[str]:
    """The dependencies that come from the accelerator index (those in the index table), by name."""
    names = (canonicalize_name(Requirement(dep).name) for dep in dependencies)
    return sorted({name for name in names if name in INDEX_TABLE})


def lock_project(request: LockRequest) -> str:
    """The ``pyproject.toml`` the lock resolves (MVP-D-066): the dependencies, and with an accelerator
    index, that index as an explicit one with only the index table's packages pinned to it, so that
    every other package comes from PyPI."""
    lines = ["[project]", 'name = "servemi-lock"', 'version = "0"', "dependencies = ["]
    lines += [f"    {_toml_string(dep)}," for dep in request.dependencies]
    lines.append("]")
    if request.index is not None:
        lines += ["", "[[tool.uv.index]]", 'name = "accelerator"', f"url = {_toml_string(request.index)}"]
        lines += ["explicit = true", "", "[tool.uv.sources]"]
        lines += [
            f'{name} = {{ index = "accelerator" }}' for name in accelerator_packages(request.dependencies)
        ]
    return "\n".join(lines) + "\n"


def resolve(request: LockRequest, target: Path, cache_dir: Path | None = None) -> None:
    """Resolve ``request`` with ``uv pip compile`` for its Python and platform, into ``target``.

    With ``cache_dir``, ServeMI's own distributions are found as local wheels when they are installed
    from a source tree (a stopgap until they are on an index, MVP-D-053).
    """
    local = _local(request, cache_dir)
    digest = inputs_hash(lock_request_inputs(request, local))
    with tempfile.TemporaryDirectory(prefix="servemi-lock-") as tmp:
        project = Path(tmp) / "pyproject.toml"
        project.write_text(lock_project(request), encoding="utf-8")
        produced = Path(tmp) / "pylock.toml"
        args = [
            "pip",
            "compile",
            str(project),
            "--python-version",
            request.python,
            "--python-platform",
            request.platform,
            "--generate-hashes",
            "--no-header",
            "-o",
            str(produced),
        ]
        if local is not None:
            assert cache_dir is not None
            wheels = local_wheels(cache_dir)
            if wheels is not None:
                args += ["--find-links", str(wheels)]
        run_uv(args)
        text = produced.read_text(encoding="utf-8")
    target.write_text(text.rstrip("\n") + "\n" + _table(request, digest, local), encoding="utf-8")


def _local(request: LockRequest, cache_dir: Path | None) -> str | None:
    if cache_dir is None or not needs_local_wheels(request.dependencies):
        return None
    return local_sources_digest()


def _stale(path: Path, request: LockRequest, local: str | None = None) -> list[str]:
    found = lock_inputs(path)
    wanted = lock_request_inputs(request, local)
    if found is None:
        return [f"stale lock: {path} has no consistent [tool.servemi] table, so its inputs are not known"]
    _, inputs = found
    lines = []
    for key in ("dependencies", "python", "index", "platform", "local_wheels"):
        if inputs.get(key) != wanted.get(key):
            lines.append(
                f"stale lock: {key} changed (was {inputs.get(key)!r}, now {wanted.get(key)!r}): {path}"
            )
    return lines


def lock_stage(
    requests: list[LockRequest],
    run: Path,
    earlier: list[Path],
    given: list[Path],
    cache_dir: Path | None = None,
) -> dict[str, Path]:
    """Write every lock the packager asked for into ``run``: from ``--lock`` files (a matching hash),
    from an earlier run (a matching hash, no resolver), or by resolving."""
    by_hash = {}
    for candidate in given:
        found = lock_inputs(candidate)
        if found is not None:
            by_hash.setdefault(found[0], candidate)
    locks: dict[str, Path] = {}
    errors: list[str] = []
    for request in requests:
        local = _local(request, cache_dir)
        digest = inputs_hash(lock_request_inputs(request, local))
        target = run / request.filename
        chosen = by_hash.get(digest)
        if chosen is None and given:
            # the lock the user passed for this request: the one with its file name, or the only one
            mine = [g for g in given if g.name == request.filename] or (given if len(given) == 1 else [])
            errors.extend(line for g in mine for line in _stale(g, request, local))
            if not mine:
                errors.append(f"stale lock: no --lock file has the inputs of {request.filename} ({digest})")
            continue
        if chosen is not None:
            target.write_bytes(chosen.read_bytes())
            log.info(f"lock: using {chosen}")
        else:
            reused = next((p for p in earlier if p.name == request.filename and _hash_of(p) == digest), None)
            if reused is not None:
                target.write_bytes(reused.read_bytes())
                log.info(f"lock: reusing {reused}")
            else:
                log.info(f"lock: resolving {request.filename}")
                resolve(request, target, cache_dir)
        locks[request.filename] = target
    if errors:
        raise ServemiError(errors, exit_code=EXIT_INVALID)
    return locks


def _hash_of(path: Path) -> str | None:
    found = lock_inputs(path)
    return found[0] if found else None


def earlier_locks(spec_packages_dir: Path) -> list[Path]:
    """Every ``pylock*.toml`` under ``packages/<spec name>/*/*/``, newest run first."""
    found = [p for p in spec_packages_dir.glob("*/*/pylock*.toml") if p.is_file() and not p.is_symlink()]
    return sorted(found, key=lambda p: p.parent.name, reverse=True)
