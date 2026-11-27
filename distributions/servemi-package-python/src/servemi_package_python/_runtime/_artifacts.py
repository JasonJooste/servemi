# SPDX-License-Identifier: MIT-0
"""Artifacts: the manifest, where each one is, verifying and fetching them (MVP-V-013).

Every artifact is checked against its sha256 each time the model is built (R-SEC-001); ``fetch``
downloads what is missing, trying ``artifact_sources`` first and then the manifest's sources.
"""

from __future__ import annotations

import hashlib
import ipaddress
import json
import logging
import shutil
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from ._wire import EnvironmentFailure

__all__ = ["fetch", "load_manifest", "paths_of", "verify"]

log = logging.getLogger("servemi.package")
_CHUNK = 1 << 20


def load_manifest(package_dir: Path) -> dict[str, Any]:
    return json.loads((package_dir / "_manifest.json").read_text(encoding="utf-8"))["artifacts"]


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(_CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def _files(
    manifest: Mapping[str, Any], artifacts_dir: Path, package_dir: Path
) -> Iterator[tuple[str, str, Path, dict]]:
    """``(artifact name, label, path on disk, manifest entry of the file)`` for every file."""
    for name, entry in manifest.items():
        kind = entry["kind"]
        if kind == "file":
            yield name, name, artifacts_dir / name / entry["filename"], entry
        elif kind == "bundled":
            yield name, name, package_dir / entry["path"], entry
        else:
            for relative, item in entry["files"].items():
                yield name, f"{name}/{relative}", artifacts_dir / name / relative, item


def paths_of(manifest: Mapping[str, Any], artifacts_dir: Path, package_dir: Path) -> dict[str, Path]:
    """What ``artifact_paths`` receives: a file, a group's directory or the bundled file."""
    out: dict[str, Path] = {}
    for name, entry in manifest.items():
        if entry["kind"] == "file":
            out[name] = artifacts_dir / name / entry["filename"]
        elif entry["kind"] == "bundled":
            out[name] = package_dir / entry["path"]
        else:
            out[name] = artifacts_dir / name
    return out


def verify(manifest: Mapping[str, Any], artifacts_dir: Path, package_dir: Path, package: str) -> None:
    """Check that every artifact is present and has its checksum, naming the first failures."""
    problems: list[str] = []
    for _, label, path, entry in _files(manifest, artifacts_dir, package_dir):
        if not path.is_file():
            problems.append(f"artifact {label} is missing ({path}); run `{package} fetch`")
        elif (found := sha256_of(path)) != entry["sha256"]:
            problems.append(
                f"artifact {label} is corrupted: sha256 {found}, expected {entry['sha256']} ({path})"
            )
    if problems:
        raise EnvironmentFailure("; ".join(problems), [{"path": "", "message": m} for m in problems])


# -- sources ------------------------------------------------------------------------------------


def _is_loopback(host: str | None) -> bool:
    if not host:
        return False
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def check_source(source: str) -> None:
    """Fail for a scheme that isn't supported (MVP-D-008)."""
    parsed = urllib.parse.urlparse(source)
    scheme = parsed.scheme
    if scheme in ("https", "file"):
        return
    if scheme == "http" and _is_loopback(parsed.hostname):
        return
    if scheme == "http":
        raise EnvironmentFailure(
            f"{source}: http:// sources are only allowed for loopback hosts; use https://"
        )
    raise EnvironmentFailure(f"{source}: {scheme or 'this kind of'} sources are not implemented yet")


def _download(source: str, target: Path) -> str:
    """Write ``source`` to ``target``; returns the sha256 of what was written."""
    digest = hashlib.sha256()
    parsed = urllib.parse.urlparse(source)
    if parsed.scheme == "file":
        stream = Path(urllib.request.url2pathname(parsed.path)).open("rb")
    else:
        stream = urllib.request.urlopen(source, timeout=60)  # noqa: S310  (scheme checked above)
    with stream, target.open("wb") as out:
        for block in iter(lambda: stream.read(_CHUNK), b""):
            digest.update(block)
            out.write(block)
    return digest.hexdigest()


def _prefixed(prefix: str, sha256: str) -> str:
    if "://" not in prefix:
        prefix = Path(prefix).resolve().as_uri()
    return f"{prefix.rstrip('/')}/sha256/{sha256}"


def _fetch_file(path: Path, entry: Mapping[str, Any], prefixes: Sequence[str], label: str) -> None:
    wanted = entry["sha256"]
    if path.is_file() and sha256_of(path) == wanted:
        return
    sources = [_prefixed(p, wanted) for p in prefixes] + list(entry.get("sources", []))
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    tried: list[str] = []
    for source in sources:
        check_source(source)
        if tried:
            log.warning(f"artifact {label}: {tried[-1]}; trying {source}")
        try:
            found = _download(source, part)
        except (OSError, urllib.error.URLError) as error:
            tried.append(f"{source} failed ({error})")
            part.unlink(missing_ok=True)
            continue
        if found != wanted:
            tried.append(f"{source} gave sha256 {found}")
            part.unlink(missing_ok=True)
            continue
        part.replace(path)
        return
    listing = "; ".join(tried) or "none"
    raise EnvironmentFailure(
        f"artifact {label} could not be fetched; sources tried: {listing}; expected sha256 {wanted}"
    )


def fetch(
    manifest: Mapping[str, Any],
    artifacts_dir: Path,
    package_dir: Path,
    *,
    prefixes: Sequence[str] = (),
    replacements: Mapping[str, Path] | None = None,
) -> None:
    """Make every file artifact present and verified; bundled ones are only checked."""
    replacements = dict(replacements or {})
    unknown = [name for name in replacements if name not in manifest]
    if unknown:
        raise EnvironmentFailure(f"--artifact: no artifact named {', '.join(sorted(unknown))}")
    for name in replacements:
        if manifest[name]["kind"] == "bundled":
            raise EnvironmentFailure(f"--artifact {name}: a bundled artifact is part of the package")
    problems: list[str] = []
    for name, label, path, entry in _files(manifest, artifacts_dir, package_dir):
        if entry.get("kind") == "bundled" or manifest[name]["kind"] == "bundled":
            if not path.is_file() or sha256_of(path) != entry["sha256"]:
                problems.append(f"artifact {label} of the package is damaged ({path}); reinstall the package")
            continue
        if name in replacements:
            source = Path(replacements[name])
            if manifest[name]["kind"] == "group":
                source = source / Path(label).relative_to(name)
            _copy_verified(source, path, entry, label)
            continue
        try:
            _fetch_file(path, entry, prefixes, label)
        except EnvironmentFailure as error:
            problems.append(error.message)
    if problems:
        raise EnvironmentFailure("; ".join(problems), [{"path": "", "message": m} for m in problems])


def _copy_verified(source: Path, target: Path, entry: Mapping[str, Any], label: str) -> None:
    if not source.is_file():
        raise EnvironmentFailure(f"artifact {label}: {source} is not a file")
    found = sha256_of(source)
    if found != entry["sha256"]:
        raise EnvironmentFailure(f"artifact {label}: {source} has sha256 {found}, expected {entry['sha256']}")
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    shutil.copyfile(source, part)
    part.replace(target)
