"""A spec workspace built from the spec corpus (a copy of the Python packager's conftest: test modules can't share one)."""

from __future__ import annotations

import copy
import hashlib
from pathlib import Path
from typing import Any

import pytest

from servemi.interfaces import Sidecars
from servemi.package_config import PACKAGE_CONFIG_MODELS
from servemi_spec import SPEC_HEADER, check_workspace, make_integrity, validate_spec_data
from servemi_spec.models import is_file_ref
from servemi_spec.names import distribution_name
from servemi_spec.yamlconf import dump_yaml, load_yaml_file, to_plain

CORPUS = Path(__file__).parents[2] / "servemi-spec" / "tests" / "corpus" / "valid"
ROOT = Path(__file__).parents[3]

LOCK = """lock-version = "1.0"
created-by = "test"

[[packages]]
name = "numpy"
version = "2.5.5"

[[packages]]
name = "Pydantic"
version = "2.14.4"
"""

USER_MODEL = """\
from __future__ import annotations

import os

from knn.util import helper
import knn.util as util
import knn


class KnnModel:
    def __init__(self, artifact_paths, inference_args):
        self.helper = helper
"""


def _bytes_for(name: str) -> bytes:
    return f"content of {name}\n".encode()


def build_workspace(tmp_path: Path, corpus: str) -> Path:
    """``tmp_path/<corpus>``: a workspace for the corpus spec, with every file it records."""
    data: dict[str, Any] = copy.deepcopy(to_plain(load_yaml_file(CORPUS / f"{corpus}.yaml")))
    workspace = tmp_path / corpus
    workspace.mkdir()
    code = workspace / data["model"]["code"]["dir"]
    entry = data["model"]["code"]["entry"]
    if entry:
        module = entry.split(":")[0].split(".")
        package = code.joinpath(*module[:-1])
        package.mkdir(parents=True)
        (package / "__init__.py").write_text("")
        (package / f"{module[-1]}.py").write_text(USER_MODEL)
        (package / "util.py").write_text("def helper():\n    return 1\n")
    code.mkdir(exist_ok=True)
    (code / data["model"]["code"]["steps"]).with_suffix(".py").write_text(
        "from knn.model import KnnModel\n\n\ndef load(artifact_paths, inference_args):\n    return KnnModel\n"
    )
    for name, artifact in data["artifacts"].items():
        if artifact.get("source") == "bundled":
            content = _bytes_for(name)
            path = workspace / "bundled" / artifact["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            artifact["sha256"] = hashlib.sha256(content).hexdigest()
            artifact["size"] = len(content)

    def fix(value: Any) -> Any:
        if is_file_ref(value):
            content = _bytes_for(value["file"])
            path = workspace / value["file"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            value["sha256"] = hashlib.sha256(content).hexdigest()
        elif isinstance(value, dict):
            for item in value.values():
                fix(item)
        elif isinstance(value, list):
            for item in value:
                fix(item)

    fix(data["examples"])
    data.pop("integrity", None)
    data["integrity"] = make_integrity(data, code)
    (workspace / "spec.yaml").write_text(f"{SPEC_HEADER}\n{dump_yaml(data)}")
    (workspace / "spec-provenance.yaml").write_text("meta:\n  generated_at: 2026-01-01T00:00:00Z\n")
    spec, problems = check_workspace(workspace)
    assert not problems, problems
    assert spec is not None
    return workspace


@pytest.fixture
def workspaces(tmp_path):
    return lambda corpus: build_workspace(tmp_path, corpus)


@pytest.fixture
def lock(tmp_path):
    path = tmp_path / "pylock.toml"
    path.write_text(LOCK)
    return path


@pytest.fixture
def generate_rest(tmp_path, lock):
    """``generate_rest(workspace)``: run the REST packager's generator, return (spec, config, out)."""
    from servemi_package_rest import RestPackager

    def run(workspace: Path, out: str = "out"):
        spec = validate_spec_data(to_plain(load_yaml_file(workspace / "spec.yaml")))
        data = {
            "packager": "rest",
            "package": {
                "name": spec.name,
                "version": spec.metadata.version,
                "env_prefix": spec.metadata.name.upper().replace("-", "_"),
            },
            "target": {"python": "3.12"},
            "archive": "file:///archive/",
            "deb": {
                "release": "noble",
                "arch": "amd64",
                "install_root": f"/opt/{distribution_name(spec.name)}",
                "maintainer": "Ada <ada@example.org>",
                "package_source": {"wheels": "file:///srv/wheels"},
            },
            "rest": {
                "name": f"{spec.name}-rest",
                "env_prefix": f"{spec.metadata.name.upper().replace('-', '_')}_REST",
            },
        }
        config = PACKAGE_CONFIG_MODELS["rest"].model_validate(data, context={"spec": spec})
        sidecar = tmp_path / "package-config-provenance.yaml"
        sidecar.write_text("meta:\n  generated_at: 2026-01-01T00:00:00Z\n")
        target = tmp_path / out
        RestPackager().generate(
            spec,
            workspace,
            config,
            {"pylock.toml": lock, "pylock.rest.toml": lock},
            Sidecars(workspace / "spec-provenance.yaml", sidecar),
            target,
        )
        return spec, config, target

    return run
