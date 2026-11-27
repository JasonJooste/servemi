"""Where an MLflow model comes from: a directory, ``runs:/<run_id>/<path>`` or ``models:/<name>/<version>``.

A run is read from the tracking server in ``MLFLOW_TRACKING_URI`` through its REST API; nothing here
imports ``mlflow``. The model's files are downloaded into ServeMI's artifact cache
(``<cache>/artifacts/sha256/<hash>``, MVP-D-014) and staged under ``<cache>/mlflow/`` so that the
extraction reads them like a directory.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from servemi.errors import EXIT_ENVIRONMENT, ServemiError
from servemi.interfaces import ArtifactCache, Source
from servemi_spec import sha256_file

__all__ = ["MlflowSource", "resolve"]

TRACKING_VARIABLE = "MLFLOW_TRACKING_URI"
TIMEOUT = 60


@dataclass(frozen=True)
class MlflowSource(Source):
    urls: dict[str, str] = field(default_factory=dict)  # relative path -> the URL a package fetches it from
    model_version: str | None = None  # from a ``models:/<name>/<version>`` reference


def _tracking_uri(ref: str) -> str:
    uri = os.environ.get(TRACKING_VARIABLE, "").rstrip("/")
    if not uri.startswith(("http://", "https://")):
        raise ServemiError(
            f"{ref}: a run or a registered model is read from a tracking server; "
            f"set {TRACKING_VARIABLE} to its http:// or https:// URL"
        )
    return uri


def _get(url: str) -> bytes:
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT) as response:  # noqa: S310 - http(s) only
            return response.read()
    except (urllib.error.URLError, OSError) as error:
        raise ServemiError(f"{url}: {error}", exit_code=EXIT_ENVIRONMENT) from None


def _api(base: str, endpoint: str, **query: str) -> dict[str, Any]:
    url = f"{base}/api/2.0/mlflow/{endpoint}?{urllib.parse.urlencode(query)}"
    try:
        return json.loads(_get(url))
    except json.JSONDecodeError:
        raise ServemiError(f"{url}: the tracking server didn't answer with JSON") from None


def _list(base: str, run_id: str, path: str) -> list[str]:
    """Every file below ``path`` of a run, as paths relative to the run's artifact root."""
    found: list[str] = []
    listing = _api(base, "artifacts/list", run_id=run_id, path=path)
    for entry in listing.get("files", []):
        if entry.get("is_dir"):
            found.extend(_list(base, run_id, entry["path"]))
        else:
            found.append(entry["path"])
    return found


def _stage(cache: ArtifactCache, key: str, files: dict[str, bytes]) -> Path:
    """Write downloaded files into the cache by hash, and stage them as a directory."""
    stage = cache.root / "mlflow" / hashlib.sha256(key.encode()).hexdigest()[:16]
    shutil.rmtree(stage, ignore_errors=True)
    for relative, data in files.items():
        digest = hashlib.sha256(data).hexdigest()
        blob = cache.path_for(digest)
        if not blob.is_file():
            blob.parent.mkdir(parents=True, exist_ok=True)
            part = blob.with_name(f"{digest}.part")
            part.write_bytes(data)
            part.replace(blob)
        target = stage / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(blob, target)
    return stage


def _run(ref: str, run_id: str, path: str, cache: ArtifactCache, version: str | None) -> MlflowSource:
    base = _tracking_uri(ref)
    prefix = path.strip("/")
    names = _list(base, run_id, prefix)
    if not any(n == f"{prefix}/MLmodel" if prefix else n == "MLmodel" for n in names):
        raise ServemiError(f"{ref}: run {run_id} has no MLmodel under {prefix or '/'} (not an MLflow model)")
    files: dict[str, bytes] = {}
    urls: dict[str, str] = {}
    for name in names:
        relative = name[len(prefix) + 1 :] if prefix else name
        query = urllib.parse.urlencode({"path": name, "run_id": run_id})
        urls[relative] = f"{base}/get-artifact?{query}"
        files[relative] = _get(urls[relative])
    root = _stage(cache, f"{base}|{run_id}|{prefix}", files)
    return MlflowSource(root=root, ref=ref, revision=f"mlflow-run:{run_id}", urls=urls, model_version=version)


def _directory(ref: str, root: Path) -> MlflowSource:
    if not (root / "MLmodel").is_file():
        raise ServemiError(f"{ref}: not an MLflow model directory (no MLmodel file)")
    root = root.resolve()
    urls = {
        path.relative_to(root).as_posix(): path.as_uri()
        for path in sorted(root.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }
    revision = None
    try:
        run_id = (yaml.safe_load((root / "MLmodel").read_text(encoding="utf-8")) or {}).get("run_id")
        revision = f"mlflow-run:{run_id}" if run_id else None
    except (OSError, yaml.YAMLError, AttributeError):
        pass  # extraction reports an unreadable MLmodel
    return MlflowSource(root=root, ref=ref, revision=revision, urls=urls)


def resolve(ref: str, cache: ArtifactCache) -> MlflowSource:
    if ref.startswith("runs:/"):
        run_id, _, path = ref.removeprefix("runs:/").lstrip("/").partition("/")
        if not run_id or not path:
            raise ServemiError(f"{ref}: expected runs:/<run_id>/<artifact path>")
        return _run(ref, run_id, path, cache, None)
    if ref.startswith("models:/"):
        name, _, version = ref.removeprefix("models:/").lstrip("/").partition("/")
        if not name or not version.isdigit():
            raise ServemiError(f"{ref}: expected models:/<name>/<version> (a version number)")
        base = _tracking_uri(ref)
        found = _api(base, "model-versions/get", name=name, version=version).get("model_version", {})
        source = str(found.get("source", ""))
        if not source.startswith("runs:/"):
            raise ServemiError(f"{ref}: the model version's source is {source!r}, not a runs:/ URI")
        run_id, _, path = source.removeprefix("runs:/").partition("/")
        return _run(ref, run_id, path, cache, version)
    if "://" in ref or ref.startswith(("s3:", "gs:", "dbfs:")):
        raise ServemiError(f"{ref}: only directories, runs:/ and models:/ references are supported")
    root = Path(ref)
    if not root.is_dir():
        raise ServemiError(
            f"{ref}: not a directory (`servemi import mlflow` takes a model directory or a runs:/ URI)"
        )
    return _directory(ref, root)


def checksum(path: Path) -> str:
    return sha256_file(path)
