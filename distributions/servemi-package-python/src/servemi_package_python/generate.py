"""Generating a Python package's source (MVP-V-007 stage 5, MVP-V-008).

Deterministic by construction (R-FUNC-PKG-003): mappings are iterated in spec order, file lists are
sorted, files are written as UTF-8 with ``\\n`` line endings, nothing carries a timestamp, and the two
provenance sidecars are copied verbatim.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tomllib
from collections.abc import Iterable
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from packaging.utils import canonicalize_name
from packaging.version import Version

from servemi import __version__
from servemi.interfaces import Sidecars
from servemi.package_config import PythonConfig
from servemi.packaging.config_stage import config_text
from servemi.packaging.lock import accelerator_packages
from servemi_package_python.docs import describe_docs, indent_docstring
from servemi_package_python.rewrite import rewrite_imports, top_level_names
from servemi_package_python.schema import SchemaContext, schema_context
from servemi_spec import Spec, spec_data
from servemi_spec.models import (
    FileArtifact,
    Group,
    PythonField,
    TableField,
    TensorField,
)
from servemi_spec.names import distribution_name, module_name
from servemi_spec.workspace import SPEC_FILE

HERE = Path(__file__).parent
TEMPLATES = HERE / "templates"

__all__ = ["generate_source", "module_name", "runtime_dependencies", "source_hash"]

#: What every package needs besides the spec's own dependencies (MVP-V-008): the runtime library,
#: from the release that has the API the generated code calls. Its own requirements are the
#: libraries the generated code uses (MVP-D-050).
RUNTIME_REQUIREMENT = "servemi-inference-runtime>=0.1.0"
EPOCH_FIXED = "315532800"  # 1980-01-01, the earliest time a wheel can record


def runtime_dependencies(spec: Spec) -> list[str]:
    """What the generated package needs besides the spec's own dependencies."""
    return [RUNTIME_REQUIREMENT]


def all_dependencies(spec: Spec) -> list[str]:
    """The spec's requirements as written, then the runtime library (without repeating a line)."""
    found = list(spec.environment.dependencies)
    return found + [dep for dep in runtime_dependencies(spec) if dep not in found]


def _environment() -> Environment:
    env = Environment(
        loader=FileSystemLoader(TEMPLATES),
        undefined=StrictUndefined,
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
        autoescape=False,
    )
    env.filters["tojson"] = lambda value: json.dumps(value, ensure_ascii=False)
    env.filters["docstring"] = lambda text, indent=4: indent_docstring(text, " " * indent)
    return env


def _write(path: Path, text: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))


def _docstring(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"""', '\\"\\"\\"')


def _describe_field(name: str, field: Any) -> dict[str, str]:
    if isinstance(field, TensorField):
        shape = ", ".join(
            f"{d.name} ({d.min}..{d.max})" if not isinstance(d, int) else str(d) for d in field.shape
        )
        text = f"tensor {field.dtype} [{shape}]"
        description = field.description
    elif isinstance(field, TableField):
        text = "table with columns " + ", ".join(
            f"`{c}` ({column.type})" for c, column in field.columns.items()
        )
        description = field.description
    else:
        assert isinstance(field, PythonField)
        text = "a " + (field.schema_.get("type") or "value")
        description = field.description or field.schema_.get("description")
    return {"name": name, "text": text + (f": {description}" if description else "")}


def _describe_parameters(spec: Spec) -> list[dict[str, str]]:
    found = []
    for name, schema in spec.io.parameters.items():
        text = f"a {schema.get('type', 'value')}, default {schema.get('default')!r}"
        if "description" in schema:
            text += f": {schema['description']}"
        found.append({"name": name, "text": text})
    return found


def _pin_marker(python: str) -> str:
    """The marker of a pin: the Python the lock was resolved for, up to the next minor release."""
    version = Version(python)
    nxt = f"{version.major}.{version.minor + 1}"
    return f'python_full_version >= "{version.base_version}" and python_full_version < "{nxt}"'


def _pins(lock: Path, target: str) -> list[str]:
    """``name==version; <marker>`` for every package of the lock (no local versions, no URLs)."""
    data = tomllib.loads(lock.read_text(encoding="utf-8"))
    inputs = data.get("tool", {}).get("servemi", {}).get("inputs", {})
    marker = _pin_marker(str(inputs.get("python") or target))
    pins = {}
    for package in data.get("packages", []):
        version = Version(str(package["version"])).public
        pins[canonicalize_name(package["name"])] = f"{package['name']}=={version}; {marker}"
    return [pins[name] for name in sorted(pins)]


def _author(name: str, email: str | None) -> str:
    inner = f"name = {json.dumps(name, ensure_ascii=False)}"
    if email:
        inner += f", email = {json.dumps(email, ensure_ascii=False)}"
    return "{ " + inner + " }"


def _file_url(source: str) -> str:
    if "://" in source:
        return source
    return Path(source).resolve().as_uri()


def _mirror(archive: str, sha256: str) -> str:
    return f"{archive.rstrip('/')}/artifacts/sha256/{sha256}"


#: The config flags every package's command line has (MVP-V-006, MVP-V-008), with their help;
#: ``--inference-args.<name>`` flags follow, one per inference argument of the spec.
CONFIG_FLAGS = [
    ("--device", "the device the model runs on (cpu in the MVP)"),
    ("--codec", "the wire codec of requests and responses (json)"),
    ("--artifacts-dir", "where the artifacts are"),
    ("--artifact-sources", "URL prefixes tried before an artifact's own source"),
    ("--log.level", "the lowest level that is logged: debug, info, warning or error"),
    ("--log.format", "log lines as text or json"),
    ("--env.reject-unknown", "an unknown package variable is an error (false: a warning)"),
]


def _steps_import(steps: str) -> tuple[str, str]:
    """``pkg.steps`` -> ``("._model.pkg", "steps")``: where ``__init__`` imports the steps module from."""
    parent, _, name = steps.rpartition(".")
    return (f"._model.{parent}" if parent else "._model"), name


def config_flags(spec: Spec) -> list[tuple[str, str]]:
    """Every config flag of the package's command line, with its help text."""
    flags = list(CONFIG_FLAGS)
    for name, schema in spec.model.inference_args.items():
        if name == "device":
            continue
        text = schema.get("description") or f"the inference argument {name}"
        flags.append((f"--inference-args.{name.replace('_', '-')}", text))
    return flags


def manifest(spec: Spec, config: PythonConfig, module: str) -> dict[str, Any]:
    """``_artifacts.json`` (MVP-V-013): per artifact, what to fetch and where from."""
    artifacts: dict[str, Any] = {}
    for name, artifact in spec.artifacts.items():
        if isinstance(artifact, Group):
            artifacts[name] = {
                "kind": "group",
                "files": {
                    path: {
                        "sha256": entry.sha256,
                        "size": entry.size,
                        "sources": [_file_url(entry.source), _mirror(config.archive, entry.sha256)],
                    }
                    for path, entry in artifact.files.items()
                },
            }
        else:
            assert isinstance(artifact, FileArtifact)
            if artifact.source == "bundled":
                artifacts[name] = {
                    "kind": "bundled",
                    "path": f"_bundled/{artifact.path}",
                    "sha256": artifact.sha256,
                    "size": artifact.size,
                }
            else:
                filename = unquote(Path(urlparse(_file_url(artifact.source)).path).name) or name
                artifacts[name] = {
                    "kind": "file",
                    "filename": filename,
                    "sha256": artifact.sha256,
                    "size": artifact.size,
                    "sources": [_file_url(artifact.source), _mirror(config.archive, artifact.sha256)],
                }
    return {"artifacts": artifacts}


def _copy_model(workspace: Path, spec: Spec, target: Path, module: str) -> None:
    code = workspace / spec.model.code.dir
    own = top_level_names(code)
    for path in sorted(p for p in code.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
        relative = path.relative_to(code)
        destination = target / relative
        if path.suffix == ".py":
            _write(destination, rewrite_imports(path.read_text(encoding="utf-8"), module, own))
        else:
            _write(destination, path.read_bytes())
    init = target / "__init__.py"
    if not init.exists():
        _write(init, "")


def _copy_files(workspace: Path, spec: Spec, package: Path) -> dict[str, str]:
    """Bundled artifacts and example files; returns the example path renames."""
    for artifact in spec.artifacts.values():
        if isinstance(artifact, FileArtifact) and artifact.source == "bundled":
            _write(
                package / "_bundled" / str(artifact.path),
                (workspace / "bundled" / str(artifact.path)).read_bytes(),
            )
    renames: dict[str, str] = {}
    examples = workspace / "examples"
    if examples.is_dir():
        for path in sorted(p for p in examples.rglob("*") if p.is_file()):
            relative = path.relative_to(examples).as_posix()
            renames[f"examples/{relative}"] = relative
            _write(package / "_examples" / relative, path.read_bytes())
    return renames


def _examples_json(spec: Spec, renames: dict[str, str]) -> str:
    def fix(value: Any) -> Any:
        if isinstance(value, dict):
            return {
                k: (renames.get(v, v) if k == "file" and isinstance(v, str) else fix(v))
                for k, v in value.items()
            }
        if isinstance(value, list):
            return [fix(v) for v in value]
        return value

    examples = fix(spec_data(spec)["examples"])
    if spec.io.batched:  # one request is one item: a table file holds that item's one row (MVP-D-069)
        for example in examples:
            for side, fields in (("request", spec.io.inputs), ("response", spec.io.outputs)):
                values = (example.get(side) or {}).get("inputs" if side == "request" else "outputs") or {}
                for name, value in values.items():
                    if (
                        isinstance(fields.get(name), TableField)
                        and isinstance(value, dict)
                        and "file" in value
                    ):
                        value["row"] = True
    return json.dumps(examples, indent=2, ensure_ascii=False) + "\n"


def generate_source(
    spec: Spec,
    workspace: Path,
    config: PythonConfig,
    locks: dict[str, Path],
    sidecars: Sidecars,
    out: Path,
) -> None:
    """Write the package's source into ``out`` (an empty or missing directory)."""
    assert spec.integrity is not None
    if out.exists():
        shutil.rmtree(out)
    env = _environment()
    package = distribution_name(config.package.name)
    module = module_name(config.package.name)
    root = out / "src" / module
    ctx: SchemaContext = schema_context(spec)
    lock = locks["pylock.toml"]
    config_yaml, config_hash = config_text(config, config.packager)
    lock_hash = hashlib.sha256(lock.read_bytes()).hexdigest()

    description = spec.metadata.description
    inputs = [_describe_field(n, f) for n, f in spec.io.inputs.items()]
    outputs = [_describe_field(n, f) for n, f in spec.io.outputs.items()]
    common = {"package": package, "module": module, "version": config.package.version}
    docs = describe_docs(spec, module)
    files: dict[Path, str] = {
        out / "pyproject.toml": env.get_template("pyproject.toml.j2").render(
            **common,
            description=description,
            license=spec.metadata.license,
            requires_python=spec.environment.python,
            authors=[_author(a.name, a.email) for a in spec.metadata.authors],
            tags=list(spec.metadata.tags),
            dependencies=all_dependencies(spec),
            source=spec.metadata.source,
            pinned=_pins(lock, config.target.python),
        ),
        out / "README.md": env.get_template("README.md.j2").render(
            **common,
            description=description,
            spec_name=spec.name,
            spec_hash=spec.integrity.spec,
            requires_python=spec.environment.python,
            target_python=config.target.python,
            index=spec.environment.index,
            accelerator=" and ".join(accelerator_packages(spec.environment.dependencies)),
            env_prefix=config.package.env_prefix,
            inputs=inputs,
            outputs=outputs,
            parameters=_describe_parameters(spec),
            license=spec.metadata.license,
            source=spec.metadata.source,
            citation=spec.metadata.citation,
            author_names=[a.name for a in spec.metadata.authors],
        ),
        root / "__init__.py": env.get_template("__init__.py.j2").render(
            **common,
            docstring=f'"""{_docstring(description)} (generated by ServeMI)."""',
            docs=docs,
            env_prefix=config.package.env_prefix,
            steps_package=_steps_import(spec.model.code.steps)[0],
            steps_name=_steps_import(spec.model.code.steps)[1],
            batched=spec.io.batched,
            device_argument="device" in spec.model.inference_args,
        ),
        root / "__main__.py": env.get_template("__main__.py.j2").render(**common),
        root / "cli.py": env.get_template("cli.py.j2").render(
            **common, env_prefix=config.package.env_prefix, config=config_flags(spec)
        ),
        root / "_schema.py": env.get_template("_schema.py.j2").render(**common, ctx=ctx),
        root / "_config.py": env.get_template("_config.py.j2").render(
            **common,
            env_prefix=config.package.env_prefix,
            inference_args=ctx.inference_args_config,
            inference_args_required=any(
                "default" not in schema for n, schema in spec.model.inference_args.items() if n != "device"
            ),
        ),
        root / "tests" / "__init__.py": "",
        root / "tests" / "test_examples.py": env.get_template("test_examples.py.j2").render(
            **common, examples=[e.name for e in spec.examples]
        ),
    }
    for path, text in files.items():
        _write(path, text)
    _write(
        root / "_artifacts.json",
        json.dumps(manifest(spec, config, module), indent=2, ensure_ascii=False) + "\n",
    )
    _copy_model(workspace, spec, root / "_model", module)
    renames = _copy_files(workspace, spec, root)
    _write(root / "_examples" / "examples.json", _examples_json(spec, renames))
    servemi = root / "_servemi"
    _write(servemi / "spec.yaml", (workspace / SPEC_FILE).read_bytes())
    _write(servemi / "package-config.yaml", config_yaml)
    _write(servemi / "pylock.toml", lock.read_bytes())
    _write(servemi / "spec-provenance.yaml", sidecars.spec.read_bytes() if sidecars.spec.is_file() else b"")
    _write(servemi / "package-config-provenance.yaml", sidecars.package_config.read_bytes())
    build = {
        "servemi_version": __version__,
        "spec_hash": spec.integrity.spec,
        "package_config_hash": config_hash,
        "lock_hash": lock_hash,
    }
    _write(servemi / "build.json", json.dumps(build, indent=2) + "\n")


def source_hash(src: Path) -> str:
    """sha256 over the sorted ``<path>\\0<sha256>\\n`` lines of every file under ``src``, leaving out
    the provenance sidecars and ``_servemi/build.json`` (R-FUNC-PKG-003)."""
    lines: list[str] = []
    for path in sorted(p for p in src.rglob("*") if p.is_file()):
        relative = path.relative_to(src).as_posix()
        if relative.endswith("-provenance.yaml") or relative.endswith("_servemi/build.json"):
            continue
        lines.append(f"{relative}\0{hashlib.sha256(path.read_bytes()).hexdigest()}\n")
    return hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()


def sorted_files(root: Path) -> Iterable[Path]:
    return sorted(p for p in root.rglob("*") if p.is_file())
