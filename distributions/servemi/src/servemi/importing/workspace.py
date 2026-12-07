"""Spec workspaces on disk (R-FUNC-IMP-014, MVP-V-005): names, ``latest``, ``.gitignore``, pruning."""

from __future__ import annotations

import os
import re
import shutil
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from servemi_spec.workspace import SPEC_FILE

__all__ = [
    "create_run",
    "create_workspace",
    "is_successful",
    "previous_successful",
    "prune_failed",
    "runs",
    "set_latest",
]

_NAME = re.compile(r"^(\d{8}T\d{6}Z)(?:-(\d+))?$")
LATEST = "latest"


def _order(path: Path) -> tuple[str, int]:
    match = _NAME.match(path.name)
    assert match is not None
    return match.group(1), int(match.group(2) or 1)


def runs(spec_dir: Path) -> list[Path]:
    """The workspaces of one spec name, oldest first."""
    if not spec_dir.is_dir():
        return []
    found = [p for p in spec_dir.iterdir() if p.is_dir() and not p.is_symlink() and _NAME.match(p.name)]
    return sorted(found, key=_order)


def is_successful(workspace: Path) -> bool:
    """A workspace is successful when it holds ``spec.yaml`` (MVP-V-005)."""
    return (workspace / SPEC_FILE).is_file()


def create_workspace(specs_dir: Path, spec_name: str, now: datetime | None = None) -> Path:
    """Make ``specs/<spec name>/<UTC timestamp>/`` (``-2``, ``-3``… when the second is taken) and
    ``specs/.gitignore``."""
    return create_run(specs_dir, spec_name, now=now)


def create_run(root: Path, *parts: str, now: datetime | None = None) -> Path:
    """Make ``<root>/<parts…>/<UTC timestamp>/`` and ``<root>/.gitignore``: a spec workspace
    (``parts`` is the spec name) or a package run (the spec name and the packager)."""
    root.mkdir(parents=True, exist_ok=True)
    ignore = root / ".gitignore"
    if not ignore.exists():
        ignore.write_text("*\n", encoding="utf-8")
    stamp = (now or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    parent = root.joinpath(*parts)
    parent.mkdir(parents=True, exist_ok=True)
    # one past the highest suffix of this second, so that a pruned name is never reused (and a new
    # run never sorts before an older one)
    taken = [_order(p)[1] for p in runs(parent) if _order(p)[0] == stamp]
    number = max(taken) + 1 if taken else 1
    while True:
        path = parent / (stamp if number == 1 else f"{stamp}-{number}")
        try:
            path.mkdir()
        except FileExistsError:
            number += 1
            continue
        return path


def set_latest(workspace: Path) -> None:
    """Point ``latest`` (a relative symlink, replaced atomically) at ``workspace``."""
    link = workspace.parent / LATEST
    temporary = workspace.parent / f".{LATEST}.{os.getpid()}"
    temporary.unlink(missing_ok=True)
    temporary.symlink_to(workspace.name)
    os.replace(temporary, link)


def previous_successful(spec_dir: Path, before: Path) -> Path | None:
    """The newest successful workspace of the spec name other than ``before``."""
    for path in reversed(runs(spec_dir)):
        if path != before and is_successful(path):
            return path
    return None


def prune_failed(spec_dir: Path, keep: int, successful: Callable[[Path], bool] = is_successful) -> list[Path]:
    """Delete the oldest failed workspaces (or runs) beyond ``keep``; never the one ``latest`` points
    to, and never a successful one."""
    target = (spec_dir / LATEST).resolve() if (spec_dir / LATEST).is_symlink() else None
    failed = [p for p in runs(spec_dir) if not successful(p)]
    removed: list[Path] = []
    excess = len(failed) - keep
    for path in failed:
        if excess <= 0:
            break
        if target is not None and path.resolve() == target:
            continue
        shutil.rmtree(path)
        removed.append(path)
        excess -= 1
    return removed
