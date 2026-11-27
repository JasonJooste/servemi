"""The MLflow importer (``servemi import mlflow <ref>``, MVP-D-011, R-FUNC-IMP-020).

It reads ``MLmodel``, ``requirements.txt`` and ``python_env.yaml`` as data and never imports ``mlflow`` or
the model. The model's files become one artifact group, ``mlflow_model``.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, ClassVar

import yaml
from packaging.requirements import InvalidRequirement, Requirement
from packaging.version import InvalidVersion, Version
from pydantic import BaseModel

from servemi.errors import ServemiError
from servemi.importer_settings import MlflowImporterSettings
from servemi.interfaces import ArtifactCache, Extraction, Source
from servemi_import_mlflow.signature import IoRead, read_signature
from servemi_import_mlflow.sources import MlflowSource, resolve
from servemi_spec import Spec, sha256_file
from servemi_spec._runtime.yamlconf import Assignment, assignments_from_mapping

__all__ = ["IMPORTER", "MlflowImporter"]

EXTRACTED = "extracted"
STEPS_MODULE = "_servemi_steps"
GROUP = "mlflow_model"
_BODY = Path(__file__).with_name("_steps_body.py")
_LOCAL_VERSION = re.compile(r"(==\s*[^\s;,+]+)\+[A-Za-z0-9.]+")


def _add(out: Extraction, path: tuple[str | int, ...], value: Any) -> None:
    if isinstance(value, dict) and value:
        out.extracted.extend(assignments_from_mapping(value, EXTRACTED, prefix=path))
    else:
        out.extracted.append(Assignment(path, value, EXTRACTED))


def _read_yaml(path: Path, out: Extraction) -> Any:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as error:
        out.errors.append(f"{path.name}: {error}")
        return None


def dependencies(text: str) -> list[str]:
    """The lines of ``requirements.txt``, with local versions (``+cpu``, ``+cu121``) stripped."""
    found: list[str] = []
    for line in text.splitlines():
        line = line.split(" #")[0].strip()
        if not line or line.startswith(("#", "-")):
            continue
        line = _LOCAL_VERSION.sub(r"\1", line)
        try:
            Requirement(line)
        except InvalidRequirement:
            continue  # not a requirement (a URL, a path): the spec admits only named ranges
        found.append(line)
    return found


class MlflowImporter:
    name: ClassVar[str] = "mlflow"
    distribution: ClassVar[str] = "servemi-import-mlflow"
    settings_model: ClassVar[type[BaseModel]] = MlflowImporterSettings

    def download(self, ref: str, settings: BaseModel, cache: ArtifactCache) -> Source:
        return resolve(ref, cache)

    def extract(self, source: Source, settings: BaseModel, given: dict[str, Any]) -> Extraction:
        assert isinstance(source, MlflowSource)
        out = Extraction()
        root = source.root
        model = _read_yaml(root / "MLmodel", out)
        if not isinstance(model, dict):
            out.errors.append("MLmodel: not a YAML mapping")
            return out
        out.meta["libraries"] = {
            "pyyaml": yaml.__version__,
            **({"mlflow": str(model["mlflow_version"])} if model.get("mlflow_version") else {}),
        }
        # the files: one group, every file with its source URL, checksum and size
        files = {}
        for relative, url in source.urls.items():
            path = root / relative
            files[relative] = {"source": url, "sha256": sha256_file(path), "size": path.stat().st_size}
        _add(out, ("artifacts", GROUP), {"files": files})
        _add(out, ("model", "code", "dir"), "code")
        _add(out, ("model", "code", "entry"), None)
        _add(out, ("model", "code", "steps"), STEPS_MODULE)
        _add(out, ("io", "batched"), True)
        out.defaults.append(
            (Assignment(("model", "inference_args"), {}, "default"), "an MLflow model has none")
        )
        out.defaults.append((Assignment(("$defs",), {}, "default"), "no records"))
        # the signature
        signature = model.get("signature")
        io = read_signature(signature if isinstance(signature, dict) else None)
        out.errors.extend(io.errors)
        out.notes.update(io.notes)
        out.suggestions.update(io.suggestions)
        if io.inputs is not None:
            _add(out, ("io", "inputs"), io.inputs)
        if io.outputs is not None:
            _add(out, ("io", "outputs"), io.outputs)
        _add(out, ("io", "parameters"), io.parameters or {})
        if io.outputs and "predictions" in io.outputs and io.output_names.get("predictions") is None:
            out.defaults.append(
                (
                    Assignment(("io", "outputs", "predictions"), {}, "default"),
                    "a bare output is named predictions",
                )
            )
        if io.inputs and "data" in io.inputs and io.inputs_form in ("unnamed-tensor", "unnamed-column"):
            out.defaults.append(
                (Assignment(("io", "inputs", "data"), {}, "default"), "an unnamed input is named data")
            )
        # the environment
        requirements = root / "requirements.txt"
        if requirements.is_file():
            found = dependencies(requirements.read_text(encoding="utf-8"))
            if not any(re.match(r"pandas\b", line, re.I) for line in found):
                found.append("pandas>=2.1")  # the steps module and pyfunc convert through pandas
            _add(out, ("environment", "dependencies"), found)
        else:
            out.notes[("environment", "dependencies")] = (
                "the model has no requirements.txt; list its dependencies in a config file"
            )
        out.notes[("environment", "python")] = "state the Python versions the package may run on"
        env = root / "python_env.yaml"
        python = _read_yaml(env, out).get("python") if env.is_file() else None
        if python is None:
            python = (model.get("flavors", {}).get("python_function") or {}).get("python_version")
        if python:
            try:
                minor = Version(str(python)).release[:2]
                out.suggestions[("environment", "python")] = (
                    f">=3.{max(minor[1] if len(minor) > 1 else 11, 11)}"
                )
                out.notes[("environment", "python")] = (
                    f"the model was logged with Python {python}; state the versions the package may run on"
                )
            except InvalidVersion:
                pass
        if source.model_version:
            _add(out, ("metadata", "version"), source.model_version)
        out.state = io
        return out

    def check(self, spec_data: dict[str, Any], extraction: Extraction) -> list[str]:
        return []

    def canonicalise(
        self, source: Source, settings: BaseModel, spec: Spec, code: Path, extraction: Extraction
    ) -> None:
        io = extraction.state
        assert isinstance(io, IoRead)
        form = io.inputs_form
        if form is None:
            raise ServemiError(
                "io.inputs: the steps module needs the form of the model's input (state it in the signature)"
            )
        outputs: dict[str, Any] = {}
        for name, field in spec.io.outputs.items():
            entry: dict[str, Any] = {"kind": field.kind, "mlflow": io.output_names.get(name)}
            if field.kind == "tensor":
                entry["dtype"] = field.dtype
            outputs[name] = entry
        config = {
            "inputs_form": form,
            "input_names": list(spec.io.inputs),
            "parameters": list(spec.io.parameters),
            "outputs": outputs,
            "output_form": getattr(settings, "output_form", "unknown"),
        }
        body = _BODY.read_text(encoding="utf-8")
        marker = "CONFIG: dict[str, Any] = {}  # replaced by the importer"
        assert marker in body
        code.mkdir(parents=True, exist_ok=True)
        (code / f"{STEPS_MODULE}.py").write_text(
            body.replace(marker, f"CONFIG: dict[str, Any] = {config!r}"), encoding="utf-8"
        )


IMPORTER = MlflowImporter
