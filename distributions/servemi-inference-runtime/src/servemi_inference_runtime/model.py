"""The steps of a generated package's ``Model`` (MVP-V-008), each one call from generated code.

A generated ``Model`` is a plain class: its ``__init__``, ``predict`` and ``predict_batch`` are
written out in the package and call these functions by name, so what happens is readable there
without opening this library (vision design principle 2, MVP-D-054).
"""

import contextlib
import importlib
import json
import logging
import sys
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from servemi_spec.yamlconf import load_yaml_file, to_plain

from . import artifacts as _artifacts
from . import install_check as _install_check
from .wire import EnvironmentFailure, ModelFailure, WireError, errors_from_validation

__all__ = [
    "check_artifacts",
    "config_from",
    "fetch_artifacts",
    "loading_model",
    "metadata",
    "model_errors",
    "outputs_from",
    "version_text",
]

log = logging.getLogger("servemi.package")

M = TypeVar("M", bound=BaseModel)


def config_from(config_class: type[BaseModel], config: Any, fields: Mapping[str, Any]) -> Any:
    """The config given, or one built from ``fields`` (an invalid field is an :class:`EnvironmentFailure`)."""
    if config is not None and fields:
        raise TypeError("pass a config or fields, not both")
    if config is None:
        try:
            return config_class(**fields)
        except ValidationError as error:
            errors = errors_from_validation(error)
            detail = "; ".join(f"{e['path']}: {e['message']}" for e in errors)
            raise EnvironmentFailure(f"invalid configuration: {detail}", errors) from None
    if not isinstance(config, config_class):
        raise TypeError(f"config must be a {config_class.__name__}")
    return config


def _warn_about_accelerators(package: str) -> None:
    for warning in _install_check.accelerator_warnings(package):
        log.warning(warning)


def check_artifacts(package_dir: Path, config: Any) -> dict[str, Path]:
    """Verify every artifact against ``_artifacts.json`` and return where each one is, by name."""
    _warn_about_accelerators(config.package)
    manifest = _artifacts.load_manifest(package_dir)
    _artifacts.verify(manifest, config.artifacts_dir, package_dir, config.package)
    return _artifacts.paths_of(manifest, config.artifacts_dir, package_dir)


def fetch_artifacts(package_dir: Path, config: Any, replacements: Mapping[str, Path] | None = None) -> None:
    """Download every artifact missing from the artifacts directory, and verify all of them."""
    _warn_about_accelerators(config.package)
    _artifacts.fetch(
        _artifacts.load_manifest(package_dir),
        config.artifacts_dir,
        package_dir,
        prefixes=config.artifact_sources,
        replacements=replacements,
    )


@contextlib.contextmanager
def _user_module_names(package_dir: Path, module: str) -> Iterator[None]:
    """While the model loads, the user's own modules are also known by their original names.

    The user's code is copied to ``<module>._model`` and its imports rewritten (MVP-D-017), but a
    pickle written next to it names a class by its original module (``knn.features.Scaler``).
    Every module of the copy is imported and put in ``sys.modules`` under that name, unless the
    name is taken, and removed again afterwards. A module that fails to import is left out: if
    the pickle needs it, unpickling says so.
    """
    root = f"{module}._model"
    base = package_dir / "_model"
    added: list[str] = []
    for path in sorted(base.rglob("*.py")):
        relative = path.relative_to(base).with_suffix("")
        parts = [p for p in relative.parts if p != "__init__"]
        if not parts or parts[0].startswith("_"):
            continue
        for end in range(1, len(parts) + 1):
            original, real = ".".join(parts[:end]), f"{root}.{'.'.join(parts[:end])}"
            if original in sys.modules:
                continue
            try:
                sys.modules[original] = importlib.import_module(real)
            except Exception as error:  # noqa: BLE001 - reported only if the model needs the module
                log.debug("the module %s could not be imported for pickles: %s", original, error)
                break
            added.append(original)
    try:
        yield
    finally:
        for name in added:
            sys.modules.pop(name, None)


@contextlib.contextmanager
def loading_model(package_dir: Path, module: str) -> Iterator[None]:
    """Around importing the steps module and calling its ``load``: a missing dependency is an
    :class:`EnvironmentFailure` (exit 4), anything else the model's code raises a
    :class:`ModelFailure` (exit 3); pickles find the user's modules by their original names."""
    try:
        with _user_module_names(package_dir, module):
            yield
    except WireError:
        raise
    except ModuleNotFoundError as error:
        raise EnvironmentFailure(f"a dependency is missing: {error}") from error
    except Exception as error:
        raise ModelFailure(f"the model failed to load: {type(error).__name__}: {error}") from error


@contextlib.contextmanager
def model_errors() -> Iterator[None]:
    """Around ``preprocess``, the model and ``postprocess``: what they raise is a :class:`ModelFailure`."""
    try:
        yield
    except WireError:
        raise
    except Exception as error:
        raise ModelFailure(f"the model raised {type(error).__name__}: {error}") from error


def outputs_from(value: Any, outputs_class: type[M]) -> M:
    """``postprocess``'s mapping as ``outputs_class``; a wrong or invalid one is a :class:`ModelFailure`."""
    if isinstance(value, outputs_class):
        return value
    if not isinstance(value, Mapping):
        raise ModelFailure(f"postprocess must return a mapping, got {type(value).__name__}")
    try:
        return outputs_class(**value)
    except ValidationError as error:
        errors = errors_from_validation(error, ("outputs",))
        listing = "; ".join(f"{e['path']}: {e['message']}" for e in errors)
        raise ModelFailure(f"the model's output is not valid: {listing}", errors) from None


def metadata(package: str, version: str, package_dir: Path) -> dict[str, Any]:
    """The package's identity, from its own sidecars in ``_servemi/`` (R-OBS-002, R-BUILD-002)."""
    servemi = package_dir / "_servemi"
    spec = to_plain(load_yaml_file(servemi / "spec.yaml"))
    build = json.loads((servemi / "build.json").read_text(encoding="utf-8"))
    meta: dict[str, Any] = {}
    sidecar = servemi / "spec-provenance.yaml"
    if sidecar.is_file() and sidecar.stat().st_size:
        meta = (to_plain(load_yaml_file(sidecar)) or {}).get("meta", {})
    importer = meta.get("importer") or {}
    return {
        "package": package,
        "version": version,
        "model": {"name": spec["metadata"]["name"], "version": spec["metadata"]["version"]},
        "servemi_spec": spec["servemi_spec"],
        "servemi": build["servemi_version"],
        "importer": {"name": importer.get("name"), "version": importer.get("version")},
        "model_revision": meta.get("resolved_revision"),
        "spec_sha256": build["spec_hash"],
        "package_config_sha256": build["package_config_hash"],
        "lock_sha256": build["lock_hash"],
    }


def version_text(m: Mapping[str, Any]) -> str:
    """What ``--version`` prints, from :func:`metadata`."""
    importer = m["importer"]
    importer_text = f"{importer['name']} {importer['version']}" if importer["name"] else "unknown"
    revision = m["model_revision"] or "unknown"
    return (
        f"{m['package']} {m['version']}\n"
        f"model: {m['model']['name']} {m['model']['version']} (servemi_spec {m['servemi_spec']})\n"
        f"servemi {m['servemi']}; importer {importer_text}; model revision {revision}\n"
        f"spec sha256:{m['spec_sha256']}  package config sha256:{m['package_config_sha256']}  "
        f"lock sha256:{m['lock_sha256']}"
    )
