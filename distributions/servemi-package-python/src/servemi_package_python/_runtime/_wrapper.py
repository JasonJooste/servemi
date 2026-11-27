# SPDX-License-Identifier: MIT-0
"""The package wrapper's logic (MVP-V-008): the generated class only names its config class.

Constructing a wrapper verifies every artifact, then loads the model through the steps module.
``predict`` and ``predict_batch`` take the generated classes only; the text forms (the CLI, serve
sessions) go through :func:`_pipeline.run_json`, which calls these.
"""

from __future__ import annotations

import contextlib
import importlib
import json
import logging
import sys
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any, ClassVar, Generic, TypeVar

from pydantic import BaseModel, ValidationError

from . import _artifacts, _install_check, _schema, _settings
from ._config import PackageSettings
from ._pipeline import Pipeline
from ._testing import TestReport, run_examples
from ._wire import EnvironmentFailure, InvalidInput, ModelFailure, errors_from_validation
from ._yamlconf import load_yaml_file, to_plain

__all__ = ["TestReport", "Wrapper"]

log = logging.getLogger("servemi.package")
PACKAGE_DIR = Path(__file__).resolve().parent

C = TypeVar("C", bound=PackageSettings)


@contextlib.contextmanager
def _user_module_names() -> Iterator[None]:
    """While the model loads, the user's own modules are also known by their original names.

    The user's code is copied to ``<module>._model`` and its imports rewritten (MVP-D-017), but a
    pickle written next to it names a class by its original module (``knn.features.Scaler``).
    Every module of the copy is imported and put in ``sys.modules`` under that name, unless the
    name is taken, and removed again afterwards. A module that fails to import is left out: if
    the pickle needs it, unpickling says so.
    """
    root = f"{_settings.MODULE}._model"
    base = PACKAGE_DIR / "_model"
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


class Wrapper(Generic[C]):
    config_class: ClassVar[type[PackageSettings]]
    schema = _schema

    def __init__(self, config: C | None = None, **fields: Any) -> None:
        if config is not None and fields:
            raise TypeError("pass a config or fields, not both")
        if config is None:
            try:
                config = self.config_class(**fields)  # type: ignore[assignment]
            except ValidationError as error:
                errors = errors_from_validation(error)
                detail = "; ".join(f"{e['path']}: {e['message']}" for e in errors)
                raise EnvironmentFailure(f"invalid configuration: {detail}", errors) from None
        elif not isinstance(config, self.config_class):
            raise TypeError(f"config must be a {self.config_class.__name__}")
        self._config: C = config  # type: ignore[assignment]
        for warning in _install_check.accelerator_warnings(_settings.PACKAGE):
            log.warning(warning)
        self._manifest = _artifacts.load_manifest(PACKAGE_DIR)
        _artifacts.verify(self._manifest, config.artifacts_dir, PACKAGE_DIR, _settings.PACKAGE)
        self._pipeline = self._build()

    # -- construction ----------------------------------------------------------------------

    @classmethod
    def from_env(cls, **fields: Any) -> Wrapper[C]:
        """A wrapper configured from the config files and the ``<PREFIX>__…`` variables, with
        ``fields`` above them; an unknown variable fails (R-FUNC-CFG-008)."""
        return cls(cls.config_class.from_env(**fields))

    @classmethod
    def fetch(
        cls,
        config: C | None = None,
        *,
        replacements: Mapping[str, Path] | None = None,
        **fields: Any,
    ) -> None:
        """Download every artifact missing from the artifacts directory, and verify all of them."""
        if config is None:
            config = cls.config_class(**fields)  # type: ignore[assignment]
        for warning in _install_check.accelerator_warnings(_settings.PACKAGE):
            log.warning(warning)
        manifest = _artifacts.load_manifest(PACKAGE_DIR)
        _artifacts.fetch(
            manifest,
            config.artifacts_dir,
            PACKAGE_DIR,
            prefixes=config.artifact_sources,
            replacements=replacements,
        )

    def _build(self) -> Pipeline:
        paths = _artifacts.paths_of(self._manifest, self._config.artifacts_dir, PACKAGE_DIR)
        arguments = self._config.inference_args.model_dump()
        if "device" in _schema.InferenceArgs.model_fields:
            arguments["device"] = self._config.device
        arguments = _schema.InferenceArgs(**arguments)
        paths = _schema.ArtifactPaths(**paths)
        try:
            steps = importlib.import_module(f"{_settings.MODULE}._model.{_settings.STEPS}")
            with _user_module_names():
                model = steps.load(paths, arguments)
        except ModuleNotFoundError as error:
            raise EnvironmentFailure(f"a dependency is missing: {error}") from error
        except Exception as error:
            raise ModelFailure(f"the model failed to load: {type(error).__name__}: {error}") from error
        return Pipeline(steps, model, batched=_settings.BATCHED, schema=_schema)

    # -- the API -----------------------------------------------------------------------------

    @property
    def config(self) -> C:
        return self._config

    def _parameters(self, parameters: BaseModel | None) -> BaseModel:
        if parameters is None:
            try:
                return _schema.Params()
            except ValidationError as error:
                errors = errors_from_validation(error, ("parameters",))
                raise InvalidInput("parameters are required: " + errors[0]["path"], errors) from None
        if not isinstance(parameters, _schema.Params):
            raise TypeError(
                "predict takes Params, not "
                f"{type(parameters).__name__}; use Params(**d) or Params.model_validate(d)"
            )
        return parameters

    def predict(self, inputs: BaseModel, parameters: BaseModel | None = None) -> Any:
        if not isinstance(inputs, _schema.Inputs):
            raise TypeError(
                "predict takes Inputs, not "
                f"{type(inputs).__name__}; use Inputs(**d) or Inputs.model_validate(d)"
            )
        return self._pipeline.predict(inputs, self._parameters(parameters))

    def predict_batch(self, inputs: BaseModel, parameters: BaseModel | None = None) -> Any:
        if not isinstance(inputs, _schema.InputsBatch):
            raise TypeError(
                "predict_batch takes InputsBatch, not "
                f"{type(inputs).__name__}; use InputsBatch(**d) or InputsBatch.model_validate(d)"
            )
        return self._pipeline.predict_batch(inputs, self._parameters(parameters))

    def test(self) -> TestReport:
        """Run every example of the spec through ``predict`` and compare the outputs."""
        return run_examples(self, PACKAGE_DIR)

    # -- metadata -----------------------------------------------------------------------------

    @staticmethod
    def metadata() -> dict[str, Any]:
        """The package's identity, from its own sidecars (R-OBS-002, R-BUILD-002)."""
        servemi = PACKAGE_DIR / "_servemi"
        spec = to_plain(load_yaml_file(servemi / "spec.yaml"))
        build = json.loads((servemi / "build.json").read_text(encoding="utf-8"))
        meta: dict[str, Any] = {}
        sidecar = servemi / "spec-provenance.yaml"
        if sidecar.is_file() and sidecar.stat().st_size:
            meta = (to_plain(load_yaml_file(sidecar)) or {}).get("meta", {})
        importer = meta.get("importer") or {}
        return {
            "package": _settings.PACKAGE,
            "version": _settings.VERSION,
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
