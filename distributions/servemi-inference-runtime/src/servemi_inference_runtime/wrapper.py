"""The package wrapper's base class (MVP-V-008): what every generated wrapper has in common.

A generated wrapper names its :class:`PackageInfo` and writes its own typed ``predict`` and
``predict_batch`` (with :mod:`.predict` doing the work). Constructing a wrapper verifies every
artifact, then loads the model through the steps module. The text forms (the CLI, serve
sessions) go through :func:`.predict.run_json`, which calls ``predict`` and ``predict_batch``.
"""

from __future__ import annotations

import contextlib
import importlib
import json
import logging
import sys
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any, ClassVar, Self

from pydantic import BaseModel, ValidationError

from servemi_spec.yamlconf import load_yaml_file, to_plain

from . import artifacts as _artifacts
from . import install_check as _install_check
from .config import PackageSettings
from .predict import run_steps
from .testing import TestReport, run_examples
from .wire import EnvironmentFailure, ModelFailure, errors_from_validation

__all__ = ["PackageInfo", "TestReport", "Wrapper"]

log = logging.getLogger("servemi.package")


@dataclass(frozen=True)
class PackageInfo:
    """What a generated package tells the runtime about itself."""

    name: str  # the distribution name: ``knn-model``
    module: str  # the import name: ``knn_model``
    version: str
    env_prefix: str
    steps: str  # the module of the user's code that has ``load``, ``preprocess`` and ``postprocess``
    directory: Path  # the package's own directory
    schema: ModuleType  # the generated ``_schema``
    config_class: type[PackageSettings]


@contextlib.contextmanager
def _user_module_names(info: PackageInfo) -> Iterator[None]:
    """While the model loads, the user's own modules are also known by their original names.

    The user's code is copied to ``<module>._model`` and its imports rewritten (MVP-D-017), but a
    pickle written next to it names a class by its original module (``knn.features.Scaler``).
    Every module of the copy is imported and put in ``sys.modules`` under that name, unless the
    name is taken, and removed again afterwards. A module that fails to import is left out: if
    the pickle needs it, unpickling says so.
    """
    root = f"{info.module}._model"
    base = info.directory / "_model"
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


class Wrapper:
    info: ClassVar[PackageInfo]
    config: Any  # the generated class says which config class

    def __init__(self, config: Any = None, **fields: Any) -> None:
        info = self.info
        if config is not None and fields:
            raise TypeError("pass a config or fields, not both")
        if config is None:
            try:
                config = info.config_class(**fields)
            except ValidationError as error:
                errors = errors_from_validation(error)
                detail = "; ".join(f"{e['path']}: {e['message']}" for e in errors)
                raise EnvironmentFailure(f"invalid configuration: {detail}", errors) from None
        elif not isinstance(config, info.config_class):
            raise TypeError(f"config must be a {info.config_class.__name__}")
        self.config = config
        for warning in _install_check.accelerator_warnings(info.name):
            log.warning(warning)
        manifest = _artifacts.load_manifest(info.directory)
        _artifacts.verify(manifest, config.artifacts_dir, info.directory, info.name)
        self._steps, self._model = self._load(manifest)

    # -- construction ----------------------------------------------------------------------

    @classmethod
    def from_env(cls, **fields: Any) -> Self:
        """A wrapper configured from the config files and the ``<PREFIX>__…`` variables, with
        ``fields`` above them; an unknown variable fails (R-FUNC-CFG-008)."""
        return cls(cls.info.config_class.from_env(**fields))

    @classmethod
    def fetch(
        cls,
        config: Any = None,
        *,
        replacements: Mapping[str, Path] | None = None,
        **fields: Any,
    ) -> None:
        """Download every artifact missing from the artifacts directory, and verify all of them."""
        info = cls.info
        if config is None:
            config = info.config_class(**fields)
        for warning in _install_check.accelerator_warnings(info.name):
            log.warning(warning)
        manifest = _artifacts.load_manifest(info.directory)
        _artifacts.fetch(
            manifest,
            config.artifacts_dir,
            info.directory,
            prefixes=config.artifact_sources,
            replacements=replacements,
        )

    def _load(self, manifest: Mapping[str, Any]) -> tuple[ModuleType, Any]:
        info, config = self.info, self.config
        schema = info.schema
        paths = _artifacts.paths_of(manifest, config.artifacts_dir, info.directory)
        arguments = config.inference_args.model_dump()
        if "device" in schema.InferenceArgs.model_fields:
            arguments["device"] = config.device
        arguments = schema.InferenceArgs(**arguments)
        paths = schema.ArtifactPaths(**paths)
        try:
            steps = importlib.import_module(f"{info.module}._model.{info.steps}")
            with _user_module_names(info):
                model = steps.load(paths, arguments)
        except ModuleNotFoundError as error:
            raise EnvironmentFailure(f"a dependency is missing: {error}") from error
        except Exception as error:
            raise ModelFailure(f"the model failed to load: {type(error).__name__}: {error}") from error
        return steps, model

    def _run(self, inputs: BaseModel, parameters: BaseModel, outputs_class: type[BaseModel]) -> Any:
        """One call of the model: ``preprocess``, the model, ``postprocess``."""
        return run_steps(self._steps, self._model, inputs, parameters, outputs_class)

    def test(self) -> TestReport:
        """Run every example of the spec through ``predict`` and compare the outputs."""
        return run_examples(self, self.info.directory)

    # -- metadata -----------------------------------------------------------------------------

    @classmethod
    def metadata(cls) -> dict[str, Any]:
        """The package's identity, from its own sidecars (R-OBS-002, R-BUILD-002)."""
        info = cls.info
        servemi = info.directory / "_servemi"
        spec = to_plain(load_yaml_file(servemi / "spec.yaml"))
        build = json.loads((servemi / "build.json").read_text(encoding="utf-8"))
        meta: dict[str, Any] = {}
        sidecar = servemi / "spec-provenance.yaml"
        if sidecar.is_file() and sidecar.stat().st_size:
            meta = (to_plain(load_yaml_file(sidecar)) or {}).get("meta", {})
        importer = meta.get("importer") or {}
        return {
            "package": info.name,
            "version": info.version,
            "model": {"name": spec["metadata"]["name"], "version": spec["metadata"]["version"]},
            "servemi_spec": spec["servemi_spec"],
            "servemi": build["servemi_version"],
            "importer": {"name": importer.get("name"), "version": importer.get("version")},
            "model_revision": meta.get("resolved_revision"),
            "spec_sha256": build["spec_hash"],
            "package_config_sha256": build["package_config_hash"],
            "lock_sha256": build["lock_hash"],
        }

    @classmethod
    def version_text(cls) -> str:
        m = cls.metadata()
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
