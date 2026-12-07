"""ServeMI's own distributions as local wheels for the lock: a stopgap until they are on an index (MVP-D-053).

A generated package requires ``servemi-inference-runtime``, which requires ``servemi-spec``, and
neither is published yet. When both are installed from a local source tree (a checkout, editable or
not), the lock stage builds their wheels from that tree into ``<cache_dir>/local-wheels/<hash>/``
and passes the directory to ``uv pip compile`` with ``--find-links``. The hash covers the source
files, so a changed source gets new wheels and an unchanged one reuses them. An installation from
an index has no source tree, and then nothing is added: the index is where uv finds them.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import tempfile
from collections.abc import Iterable
from importlib import metadata
from pathlib import Path
from urllib.parse import unquote, urlparse

from servemi.packaging.uv import run_uv

log = logging.getLogger("servemi")

__all__ = ["LOCAL_DISTRIBUTIONS", "local_sources_digest", "local_wheels", "needs_local_wheels"]

# the distributions a generated package can require, directly or through another
LOCAL_DISTRIBUTIONS = ("servemi-inference-runtime", "servemi-spec")


def _canonical(name: str) -> str:
    return name.strip().lower().replace("_", "-").replace(".", "-")


def needs_local_wheels(dependencies: Iterable[str]) -> bool:
    """Whether a lock of ``dependencies`` would ask for one of ServeMI's own distributions."""
    for dependency in dependencies:
        name = dependency.split(";")[0]
        for stop in "[<>=!~ (@":
            name = name.split(stop)[0]
        if _canonical(name) in LOCAL_DISTRIBUTIONS:
            return True
    return False


def _source_tree(name: str) -> Path | None:
    """The local directory ``name`` was installed from (PEP 610 ``direct_url.json``), if any."""
    try:
        text = metadata.distribution(name).read_text("direct_url.json")
    except metadata.PackageNotFoundError:
        return None
    if not text:
        return None
    url = urlparse(json.loads(text).get("url", ""))
    if url.scheme != "file":
        return None
    path = Path(unquote(url.path))
    return path if (path / "pyproject.toml").is_file() else None


def _digest(trees: dict[str, Path]) -> str:
    hasher = hashlib.sha256()
    for name, tree in sorted(trees.items()):
        files = [tree / "pyproject.toml", *sorted((tree / "src").rglob("*"))]
        for path in files:
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            hasher.update(f"{name}/{path.relative_to(tree).as_posix()}\0".encode())
            hasher.update(path.read_bytes())
            hasher.update(b"\0")
    return hasher.hexdigest()[:16]


def _trees() -> dict[str, Path] | None:
    """The source tree of each of ServeMI's own distributions; ``None`` when one wasn't installed from
    a local source tree, or ``UV_FIND_LINKS`` is set (it then wins)."""
    if os.environ.get("UV_FIND_LINKS"):
        return None
    trees = {name: _source_tree(name) for name in LOCAL_DISTRIBUTIONS}
    found = {name: tree for name, tree in trees.items() if tree is not None}
    return found if len(found) == len(trees) else None


def local_sources_digest() -> str | None:
    """The hash of the local source trees, which names their wheels' directory and is a lock input
    (MVP-D-053); ``None`` when the wheels aren't used."""
    found = _trees()
    return None if found is None else _digest(found)


def local_wheels(cache_dir: Path) -> Path | None:
    """The directory holding wheels of ServeMI's own distributions, built if needed; ``None`` when
    they aren't used (see ``local_sources_digest``)."""
    found = _trees()
    if found is None:
        return None
    target = cache_dir / "local-wheels" / _digest(found)
    if target.is_dir() and len(list(target.glob("*.whl"))) == len(found):
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    building = Path(tempfile.mkdtemp(dir=target.parent, prefix=".building-"))
    try:
        for name, tree in sorted(found.items()):
            log.info(f"lock: building a local wheel of {name} from {tree} (it is on no index yet)")
            run_uv(["build", "--wheel", "--out-dir", str(building), "--no-progress", str(tree)])
        shutil.rmtree(target, ignore_errors=True)
        os.replace(building, target)  # whole or not at all, so a half-built directory is never used
    finally:
        shutil.rmtree(building, ignore_errors=True)
    return target
