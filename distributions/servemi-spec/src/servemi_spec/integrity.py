"""The integrity block (R-FUNC-SPEC-019, MVP-D-006).

``integrity.spec`` is the sha256 of the RFC 8785 canonical JSON of the spec's loaded data without
``integrity``, so comments and indentation don't matter and every value does. ``integrity.code``
maps every file under ``code/`` (POSIX path relative to it) to its sha256; ``__pycache__``
directories are ignored.
"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import rfc8785

__all__ = [
    "check_integrity",
    "code_hashes",
    "make_integrity",
    "sha256_file",
    "spec_hash",
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def spec_hash(data: Mapping[str, Any]) -> str:
    """sha256 of the JCS of ``data`` without its ``integrity`` key."""
    body = {key: value for key, value in data.items() if key != "integrity"}
    return hashlib.sha256(rfc8785.dumps(_plain(body))).hexdigest()


def _plain(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def code_hashes(code_dir: Path) -> dict[str, str]:
    """``{relative POSIX path: sha256}`` for every file under ``code_dir``, sorted by path."""
    hashes: dict[str, str] = {}
    if not code_dir.is_dir():
        return hashes
    for root, dirs, files in os.walk(code_dir):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for name in files:
            path = Path(root) / name
            hashes[path.relative_to(code_dir).as_posix()] = sha256_file(path)
    return dict(sorted(hashes.items()))


def make_integrity(data: Mapping[str, Any], code_dir: Path) -> dict[str, Any]:
    return {"spec": spec_hash(data), "code": code_hashes(code_dir)}


def check_integrity(data: Mapping[str, Any], code_dir: Path) -> list[str]:
    """What changed since the integrity block was written; empty when nothing did."""
    block = data.get("integrity")
    if not isinstance(block, Mapping) or "spec" not in block or "code" not in block:
        return ["integrity: the spec has no integrity block (re-import the model)"]
    problems: list[str] = []
    found = spec_hash(data)
    if found != block["spec"]:
        problems.append(
            f"integrity.spec: the spec's data changed since import "
            f"(checksum was {block['spec']}, is now {found}); edit the suggested config and re-import"
        )
    expected: Mapping[str, str] = block["code"] if isinstance(block["code"], Mapping) else {}
    actual = code_hashes(code_dir)
    for path in sorted(set(expected) | set(actual)):
        if path not in actual:
            problems.append(f"integrity.code: code/{path} was removed")
        elif path not in expected:
            problems.append(f"integrity.code: code/{path} was added")
        elif actual[path] != expected[path]:
            problems.append(f"integrity.code: code/{path} changed")
    return problems
