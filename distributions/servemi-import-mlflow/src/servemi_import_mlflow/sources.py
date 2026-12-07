"""Where an MLflow model comes from: a directory, ``runs:/<run_id>/<path>``, ``models:/<name>/<version>`` or
``models:/m-<id>``, in MLflow 2's layout (a run's artifacts) or MLflow 3's (a logged model, MVP-D-067).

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


def _run_files(base: str, run_id: str, prefix: str) -> dict[str, str] | None:
    """MLflow 2's layout: the model's files among the run's own artifacts, as ``{relative path: URL}``;
    None when the run has no ``MLmodel`` under ``prefix``."""
    names = _list(base, run_id, prefix)
    if not any(n == f"{prefix}/MLmodel" if prefix else n == "MLmodel" for n in names):
        return None
    urls: dict[str, str] = {}
    for name in names:
        relative = name[len(prefix) + 1 :] if prefix else name
        urls[relative] = f"{base}/get-artifact?{urllib.parse.urlencode({'path': name, 'run_id': run_id})}"
    return urls


def _logged_list(base: str, model_id: str, path: str = "") -> list[str]:
    """Every file of a logged model (MLflow 3), as paths relative to its artifact root."""
    found: list[str] = []
    endpoint = f"logged-models/{urllib.parse.quote(model_id)}/artifacts/directories"
    listing = _api(base, endpoint, **({"artifact_directory_path": path} if path else {}))
    for entry in listing.get("files", []):
        if entry.get("is_dir"):
            found.extend(_logged_list(base, model_id, entry["path"]))
        else:
            found.append(entry["path"])
    return found


def _logged_files(base: str, model_id: str) -> dict[str, str] | None:
    """MLflow 3's layout: a logged model's files, as ``{relative path: URL}``; None without ``MLmodel``."""
    names = _logged_list(base, model_id)
    if "MLmodel" not in names:
        return None
    files = f"{base}/ajax-api/2.0/mlflow/logged-models/{urllib.parse.quote(model_id)}/artifacts/files"
    return {name: f"{files}?{urllib.parse.urlencode({'artifact_file_path': name})}" for name in names}


def _logged_model_of_run(base: str, run_id: str, name: str) -> str | None:
    """The id of the logged model named ``name`` that run ``run_id`` produced (MLflow 3), if any."""
    outputs = _api(base, "runs/get", run_id=run_id).get("run", {}).get("outputs", {}) or {}
    for output in outputs.get("model_outputs", []) or []:
        model_id = str(output.get("model_id", ""))
        info = _api(base, f"logged-models/{urllib.parse.quote(model_id)}").get("model", {}).get("info", {})
        if model_id and info.get("name") == name:
            return model_id
    return None


def _source(
    ref: str, key: str, urls: dict[str, str], cache: ArtifactCache, revision: str, version: str | None
) -> MlflowSource:
    root = _stage(cache, key, {relative: _get(url) for relative, url in urls.items()})
    return MlflowSource(root=root, ref=ref, revision=revision, urls=urls, model_version=version)


def _run(ref: str, run_id: str, path: str, cache: ArtifactCache, version: str | None) -> MlflowSource:
    """``runs:/<run_id>/<path>``: the run's own artifacts (MLflow 2), else its logged model named
    ``<path>`` (MLflow 3)."""
    base = _tracking_uri(ref)
    prefix = path.strip("/")
    urls = _run_files(base, run_id, prefix)
    if urls is not None:
        return _source(ref, f"{base}|{run_id}|{prefix}", urls, cache, f"mlflow-run:{run_id}", version)
    model_id = _logged_model_of_run(base, run_id, prefix)
    if model_id is not None:
        return _logged(ref, model_id, cache, version)
    raise ServemiError(f"{ref}: run {run_id} has no MLmodel under {prefix or '/'} (not an MLflow model)")


def _logged(ref: str, model_id: str, cache: ArtifactCache, version: str | None) -> MlflowSource:
    """A logged model (MLflow 3), ``models:/m-<id>``."""
    base = _tracking_uri(ref)
    urls = _logged_files(base, model_id)
    if urls is None:
        raise ServemiError(f"{ref}: logged model {model_id} has no MLmodel (not an MLflow model)")
    return _source(ref, f"{base}|{model_id}", urls, cache, f"mlflow-model:{model_id}", version)


def _registered(ref: str, name: str, version: str, cache: ArtifactCache) -> MlflowSource:
    """``models:/<name>/<version>``, by the version's source: a run's artifacts (``runs:/…``, or in
    MLflow 2 the artifact URI under ``<run_id>/artifacts/``) or a logged model (``models:/m-…``)."""
    base = _tracking_uri(ref)
    found = _api(base, "model-versions/get", name=name, version=version).get("model_version", {})
    source = str(found.get("source", ""))
    run_id = str(found.get("run_id", "") or "")
    if source.startswith("runs:/"):
        source_run, _, path = source.removeprefix("runs:/").partition("/")
        return _run(ref, source_run, path, cache, version)
    if source.startswith("models:/"):
        return _logged(ref, source.removeprefix("models:/"), cache, version)
    marker = f"/{run_id}/artifacts/" if run_id else None
    if marker and marker in source:
        return _run(ref, run_id, source.split(marker, 1)[1], cache, version)
    raise ServemiError(
        f"{ref}: the model version's source is {source!r}, "
        "which is neither a run's artifacts nor a logged model"
    )


def resolve(ref: str, cache: ArtifactCache) -> MlflowSource:
    if ref.startswith("runs:/"):
        run_id, _, path = ref.removeprefix("runs:/").lstrip("/").partition("/")
        if not run_id or not path:
            raise ServemiError(f"{ref}: expected runs:/<run_id>/<artifact path>")
        return _run(ref, run_id, path, cache, None)
    if ref.startswith("models:/"):
        name, _, version = ref.removeprefix("models:/").lstrip("/").partition("/")
        if name.startswith("m-") and not version:
            return _logged(ref, name, cache, None)
        if not name or not version.isdigit():
            raise ServemiError(
                f"{ref}: expected models:/<name>/<version> (a version number) or models:/m-<logged model id>"
            )
        return _registered(ref, name, version, cache)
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
