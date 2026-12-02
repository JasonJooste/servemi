"""Generated packages, built from a spec written in the test and run for real."""

from __future__ import annotations

import copy
import hashlib
import importlib
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from servemi_spec import SPEC_HEADER, check_workspace, make_integrity
from servemi_spec.names import module_name
from servemi_spec.yamlconf import dump_yaml

BASE: dict[str, Any] = {
    "servemi_spec": "0",
    "metadata": {
        "name": "base",
        "version": "1.0.0",
        "description": "A test model.",
        "authors": [{"name": "Ada Example", "email": None}],
        "license": "MIT",
        "source": "local",
        "citation": None,
        "tags": [],
    },
    "environment": {
        "name": None,
        "python": ">=3.11",
        "dependencies": [],
        "index": None,
        "devices": ["cpu"],
        "system": {"apt": [], "conda": []},
    },
    "artifacts": {},
    "model": {"code": {"dir": "code", "entry": None, "steps": "_servemi_steps"}, "inference_args": {}},
    "$defs": {},
    "io": {"batched": False, "casting": "safe", "inputs": {}, "parameters": {}, "outputs": {}},
    "examples": [],
}


def python_field(schema: dict[str, Any]) -> dict[str, Any]:
    return {"kind": "python", "schema": schema}


@dataclass
class Built:
    name: str
    root: Path  # the package run's src/ (holds pyproject.toml and src/<module>)
    workspace: Path
    env: dict[str, str]
    remote_dir: Path | None = None
    home: Path | None = None
    module: str = ""
    _loaded: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.module = module_name(self.name)

    @property
    def src(self) -> Path:
        return self.root / "src"

    @property
    def package_dir(self) -> Path:
        return self.src / self.module

    def load(self) -> Any:
        """The generated module, imported into this process."""
        sys.path.insert(0, str(self.src))
        self._loaded.append(str(self.src))
        return importlib.import_module(self.module)

    def cli(
        self, *args: str, stdin: bytes | str = b"", env: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess:
        data = stdin.encode() if isinstance(stdin, str) else stdin
        return subprocess.run(
            [sys.executable, "-m", self.module, *args],
            input=data,
            capture_output=True,
            env={**self.env, **(env or {})},
            check=False,
            timeout=60,
        )

    def cleanup(self) -> None:
        for entry in self._loaded:
            if entry in sys.path:
                sys.path.remove(entry)
        for name in [n for n in sys.modules if n == self.module or n.startswith(self.module + ".")]:
            del sys.modules[name]


@pytest.fixture
def build(tmp_path, generate):
    made: list[Built] = []

    def run(
        name: str,
        *,
        spec: dict[str, Any],
        steps: str,
        code: dict[str, str] | None = None,
        bundled: dict[str, bytes] | None = None,
        example_files: dict[str, bytes] | None = None,
        remote: dict[str, bytes] | None = None,
        groups: dict[str, dict[str, bytes]] | None = None,
        **config: Any,
    ) -> Built:
        data = copy.deepcopy(BASE)
        data["metadata"]["name"] = name
        for key, value in spec.items():
            if (
                isinstance(value, dict)
                and isinstance(data.get(key), dict)
                and key in ("io", "model", "metadata")
            ):
                data[key].update(value)
            else:
                data[key] = value
        workspace = tmp_path / f"ws-{name}"
        code_dir = workspace / "code"
        code_dir.mkdir(parents=True)
        (code_dir / "_servemi_steps.py").write_text(steps)
        for relative, text in (code or {}).items():
            target = code_dir / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
        for artifact_name, content in (bundled or {}).items():
            path = workspace / "bundled" / artifact_name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            data["artifacts"][artifact_name] = {
                "source": "bundled",
                "path": artifact_name,
                "sha256": hashlib.sha256(content).hexdigest(),
                "size": len(content),
            }
        remote_dir = tmp_path / f"remote-{name}"
        remote_dir.mkdir()
        for artifact_name, content in (remote or {}).items():
            (remote_dir / artifact_name).write_bytes(content)
            data["artifacts"][artifact_name] = {
                "source": (remote_dir / artifact_name).as_uri(),
                "sha256": hashlib.sha256(content).hexdigest(),
                "size": len(content),
            }
        for group_name, files in (groups or {}).items():
            entries = {}
            for relative, content in files.items():
                target = remote_dir / group_name / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
                entries[relative] = {
                    "source": target.as_uri(),
                    "sha256": hashlib.sha256(content).hexdigest(),
                    "size": len(content),
                }
            data["artifacts"][group_name] = {"files": entries}
        for relative, content in (example_files or {}).items():
            path = workspace / "examples" / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        data["integrity"] = make_integrity(data, code_dir)
        (workspace / "spec.yaml").write_text(f"{SPEC_HEADER}\n{dump_yaml(data)}")
        (workspace / "spec-provenance.yaml").write_text(
            "meta:\n  servemi_version: 0.1.0\n  importer:\n    name: python\n    version: 0.1.0\n"
            "  resolved_revision: null\n"
        )
        spec_obj, problems = check_workspace(workspace)
        assert not problems and spec_obj is not None, problems
        _, _, out = generate(workspace, f"out-{name}", **config)
        home = tmp_path / f"home-{name}"
        home.mkdir()
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home),
            "XDG_CACHE_HOME": str(home / "cache"),
            "XDG_CONFIG_HOME": str(home / "config"),
            "PYTHONPATH": str(out / "src"),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        built = Built(name, out, workspace, env, remote_dir=remote_dir, home=home)
        made.append(built)
        return built

    yield run
    for built in made:
        built.cleanup()


ECHO_STEPS = """\
def load(artifact_paths, inference_args):
    print("hello from load on stdout")

    def call(text, times):
        print("hello from predict on stdout")
        if text == "boom":
            raise RuntimeError("the model blew up")
        return {"echo": text * times, "length": len(text)}

    return call


def preprocess(inputs, parameters):
    return (), {"text": inputs.text, "times": parameters.times}


def postprocess(raw):
    return raw
"""

ECHO_SPEC: dict[str, Any] = {
    "io": {
        "batched": False,
        "casting": "safe",
        "inputs": {"text": python_field({"type": "string"})},
        "parameters": {"times": {"type": "integer", "minimum": 1, "default": 1}},
        "outputs": {
            "echo": python_field({"type": "string"}),
            "length": python_field({"type": "integer"}),
        },
    },
    "examples": [
        {
            "name": "twice",
            "request": {"inputs": {"text": "ab"}, "parameters": {"times": 2}},
            "response": {"outputs": {"echo": "abab", "length": 2}},
            "tolerance": {"atol": 0, "rtol": 0},
        },
        {
            "name": "once",
            "request": {"inputs": {"text": "x"}, "parameters": {}},
            "response": None,
            "tolerance": {"atol": 0, "rtol": 0},
        },
    ],
}


@pytest.fixture
def echo(build):
    """A python-kind model that prints to stdout and can raise."""
    return build("rt-echo", spec=ECHO_SPEC, steps=ECHO_STEPS)


TENSOR_STEPS = """\
import numpy as np


def load(artifact_paths, inference_args):
    def call(x, bias, factor):
        shape = bias.shape[:-1] + (1,) * (x.ndim - bias.ndim) + bias.shape[-1:]
        return x * np.float32(factor) + bias.reshape(shape)

    return call


def preprocess(inputs, parameters):
    return (), {"x": inputs.x, "bias": inputs.bias, "factor": parameters.factor}


def postprocess(raw):
    return {"y": raw}
"""


def tensor_spec(batched: bool) -> dict[str, Any]:
    return {
        "io": {
            "batched": batched,
            "casting": "safe",
            "inputs": {
                "x": {
                    "kind": "tensor",
                    "dtype": "float32",
                    "shape": [{"name": "n", "min": 1, "max": 4}, 2],
                    "description": "The points.",
                },
                "bias": {"kind": "tensor", "dtype": "float32", "shape": [2]},
            },
            "parameters": {"factor": {"type": "number", "default": 2}},
            "outputs": {
                "y": {"kind": "tensor", "dtype": "float32", "shape": [{"name": "n", "min": 1, "max": 4}, 2]}
            },
        },
        "environment": {
            "name": None,
            "python": ">=3.11",
            "dependencies": ["numpy>=1.26"],
            "index": None,
            "devices": ["cpu"],
            "system": {"apt": [], "conda": []},
        },
        "examples": [
            {
                "name": "points",
                "request": {
                    "inputs": {
                        "x": {
                            "type": "numpy",
                            "dtype": "float32",
                            "shape": [2, 2],
                            "value": [[1, 2], [3, 4]],
                        },
                        "bias": {"type": "numpy", "dtype": "float32", "shape": [2], "value": [0.5, 0.25]},
                    },
                    "parameters": {"factor": 2},
                },
                "response": {
                    "outputs": {
                        "y": {
                            "type": "numpy",
                            "dtype": "float32",
                            "shape": [2, 2],
                            "value": [[2.5, 4.25], [6.5, 8.25]],
                        }
                    }
                },
                "tolerance": {"atol": 0.0001, "rtol": 0.0001},
            }
        ],
    }


@pytest.fixture
def tensor(build):
    return build("rt-tensor", spec=tensor_spec(False), steps=TENSOR_STEPS)


@pytest.fixture
def tensor_batched(build):
    return build("rt-tensor-b", spec=tensor_spec(True), steps=TENSOR_STEPS)


def tensor_request(points, bias=(0.5, 0.25), factor=2):
    """A single-item request body for the tensor model."""
    import json

    rows = len(points)
    return json.dumps(
        {
            "inputs": {
                "x": {
                    "type": "numpy",
                    "dtype": "float32",
                    "shape": [rows, 2],
                    "value": [list(r) for r in points],
                },
                "bias": {"type": "numpy", "dtype": "float32", "shape": [2], "value": list(bias)},
            },
            "parameters": {"factor": factor},
        }
    )


TABLE_STEPS = """\
def load(artifact_paths, inference_args):
    def call(customers, k):
        out = customers.assign(double=customers["age"].astype(float) * k)
        return out[["age", "city", "double"]]

    return call


def preprocess(inputs, parameters):
    return (), {"customers": inputs.customers, "k": parameters.k}


def postprocess(raw):
    return {"result": raw}
"""


def table_spec(batched: bool) -> dict[str, Any]:
    return {
        "io": {
            "batched": batched,
            "casting": "safe",
            "inputs": {
                "customers": {
                    "kind": "table",
                    "columns": {
                        "age": {"type": "int", "nullable": False, "minimum": 0, "maximum": 150},
                        "city": {"type": "str", "nullable": True, "enum": ["Oslo", "Lima"]},
                        "seen": {"type": "date", "nullable": False},
                        "updated": {"type": "datetime", "nullable": False},
                        "active": {"type": "bool", "nullable": False},
                    },
                }
            },
            "parameters": {"k": {"type": "number", "default": 2}},
            "outputs": {
                "result": {
                    "kind": "table",
                    "columns": {
                        "age": {"type": "int", "nullable": False},
                        "city": {"type": "str", "nullable": True},
                        "double": {"type": "float", "nullable": False},
                    },
                }
            },
        },
        "environment": {
            "name": None,
            "python": ">=3.11",
            "dependencies": ["pandas>=2.2.2"],
            "index": None,
            "devices": ["cpu"],
            "system": {"apt": [], "conda": []},
        },
        "examples": [
            {
                "name": "one-row",
                "request": {
                    "inputs": {"customers": CUSTOMER},
                    "parameters": {"k": 2},
                },
                "response": {"outputs": {"result": {"age": 31, "city": None, "double": 62.0}}},
                "tolerance": {"atol": 0, "rtol": 0},
            }
        ],
    }


CUSTOMER = {
    "age": 31,
    "city": None,
    "seen": "2026-11-26",
    "updated": "2026-11-26T10:02:11+00:00",
    "active": True,
}


@pytest.fixture
def table(build):
    return build("rt-table", spec=table_spec(False), steps=TABLE_STEPS)


@pytest.fixture
def table_batched(build):
    return build("rt-table-b", spec=table_spec(True), steps=TABLE_STEPS)


ARTIFACT_STEPS = """\
import json
from pathlib import Path


def load(artifact_paths, inference_args):
    weights = Path(artifact_paths.weights).read_bytes()
    labels = json.loads(Path(artifact_paths.labels).read_text())
    group = sorted(p.name for p in Path(artifact_paths.extra).iterdir())

    def call(text):
        return {"answer": f"{text}:{len(weights)}:{labels['name']}:{','.join(group)}"}

    return call


def preprocess(inputs, parameters):
    return (), {"text": inputs.text}


def postprocess(raw):
    return raw
"""

ARTIFACT_SPEC: dict[str, Any] = {
    "io": {
        "batched": False,
        "casting": "safe",
        "inputs": {"text": python_field({"type": "string"})},
        "parameters": {},
        "outputs": {"answer": python_field({"type": "string"})},
    },
    "examples": [
        {
            "name": "use-artifacts",
            "request": {"inputs": {"text": "t"}, "parameters": {}},
            "response": {"outputs": {"answer": "t:7:cats:MLmodel,model.bin"}},
            "tolerance": {"atol": 0, "rtol": 0},
        }
    ],
}

WEIGHTS = b"weights"
LABELS = b'{"name": "cats"}'


@pytest.fixture
def artifacts(build):
    """A model with a bundled file, a downloaded file and a downloaded group."""
    return build(
        "rt-art",
        spec=ARTIFACT_SPEC,
        steps=ARTIFACT_STEPS,
        bundled={"labels": LABELS},
        remote={"weights": WEIGHTS},
        groups={"extra": {"MLmodel": b"flavors", "model.bin": b"\x00\x01"}},
    )


class Session:
    """A test client for ``<pkg> serve --stdio`` (frames: ``<type> <media-type> <length>\\n<body>``)."""

    def __init__(self, built: Built, *args: str, env: dict[str, str] | None = None) -> None:
        self.process = subprocess.Popen(
            [sys.executable, "-m", built.module, *args, "serve", "--stdio"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env={**built.env, **(env or {})},
        )

    def send(self, kind: str, body: str | bytes) -> None:
        data = body.encode() if isinstance(body, str) else body
        self.process.stdin.write(f"{kind} application/json {len(data)}\n".encode() + data)
        self.process.stdin.flush()

    def recv(self) -> tuple[str, Any] | None:
        header = self.process.stdout.readline()
        if not header:
            return None
        kind, media, length = header.decode().rstrip("\n").split(" ")
        assert media == "application/json"
        import json

        return kind, json.loads(self.process.stdout.read(int(length)))

    def close(self) -> int:
        self.process.stdin.close()
        code = self.process.wait(timeout=10)
        self.process.stdout.close()
        self.process.stderr.close()
        return code


@pytest.fixture
def session():
    opened: list[Session] = []

    def start(built: Built, *args: str, env: dict[str, str] | None = None) -> Session:
        item = Session(built, *args, env=env)
        opened.append(item)
        return item

    yield start
    for item in opened:
        if item.process.poll() is None:
            item.process.kill()
            item.process.wait()
        for stream in (item.process.stdin, item.process.stdout, item.process.stderr):
            if stream and not stream.closed:
                stream.close()


CONFIG_STEPS = """\
import json


def load(artifact_paths, inference_args):
    def call(text):
        return {"answer": json.dumps(inference_args.model_dump(), sort_keys=True)}

    return call


def preprocess(inputs, parameters):
    return (), {"text": inputs.text}


def postprocess(raw):
    return raw
"""

CONFIG_SPEC: dict[str, Any] = {
    "model": {
        "code": {"dir": "code", "entry": None, "steps": "_servemi_steps"},
        "inference_args": {
            "device": {"type": "string"},
            "leaf_size": {"type": "integer", "minimum": 1, "default": 30},
            "mode": {"type": "string", "default": "fast"},
        },
    },
    "io": {
        "batched": False,
        "casting": "safe",
        "inputs": {"text": python_field({"type": "string"})},
        "parameters": {},
        "outputs": {"answer": python_field({"type": "string"})},
    },
    "examples": [
        {
            "name": "args",
            "request": {"inputs": {"text": "t"}, "parameters": {}},
            "response": {"outputs": {"answer": '{"device": "cpu", "leaf_size": 30, "mode": "fast"}'}},
            "tolerance": {"atol": 0, "rtol": 0},
        }
    ],
}


@pytest.fixture
def configured(build):
    """A model with inference args, to see what the config levels give it."""
    return build("rt-conf", spec=CONFIG_SPEC, steps=CONFIG_STEPS)


def answer(run):
    assert run.returncode == 0, run.stderr.decode() + run.stdout.decode()
    import json

    return json.loads(json.loads(run.stdout)["outputs"]["answer"])
