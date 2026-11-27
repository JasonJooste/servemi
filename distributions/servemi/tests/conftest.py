from __future__ import annotations

import copy
import struct
import textwrap
from pathlib import Path

import pytest

from servemi.cli import main
from servemi_spec._runtime.yamlconf import load_yaml_file, to_plain

SPEC_CORPUS = Path(__file__).parents[2] / "servemi-spec" / "tests" / "corpus" / "valid"


@pytest.fixture
def clean_env(monkeypatch, tmp_path):
    """No SERVEMI__ variables, and XDG directories inside the test's tmp_path."""
    import os

    for name in list(os.environ):
        if name.startswith("SERVEMI__") or name.startswith("XDG_"):
            monkeypatch.delenv(name)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    return home


@pytest.fixture
def knn_data():
    return copy.deepcopy(to_plain(load_yaml_file(SPEC_CORPUS / "knn-model.yaml")))


_KNN_MODEL = '''
from __future__ import annotations

from pathlib import Path

from numpydantic import NDArray, Shape
from numpydantic.dtype import Float32
from pydantic import BaseModel, Field


class Neighbour(BaseModel):
    """One neighbour."""

    label: str
    distance: float = Field(ge=0)


class Paths(BaseModel):
    weights: Path


class Args(BaseModel):
    leaf_size: int = Field(30, ge=1, description="Leaf size.")
    device: str = "cpu"


class Params(BaseModel):
    top_k: int = Field(3, ge=1)


class KnnModel:
    def __init__(self, artifact_paths: Paths, inference_args: Args) -> None:
        self.paths = artifact_paths

    def predict(self, features: NDArray[Shape["4"], Float32], parameters: Params) -> list[Neighbour]:
        return []
'''

_KNN_CONFIG = """
metadata:
  name: knn-model
  version: 1.0.0
  description: A k-nearest-neighbour classifier.
  authors:
    - name: Ada Example
  license: MIT
  source: https://example.org/knn
environment:
  python: ">=3.11"
  dependencies: [numpy>=1.26]
artifacts:
  weights:
    source: bundled
    path: weights.bin
examples:
  - request:
      inputs:
        features: {file: examples/first.npy}
      parameters: {top_k: 1}
    response:
      outputs:
        predictions:
          - {label: a, distance: 0.0}
"""

_NPY = {"float32": "<f4", "float64": "<f8", "int64": "<i8", "uint8": "|u1", "bool": "|b1"}
_SIZE = {"float32": 4, "float64": 8, "int64": 8, "uint8": 1, "bool": 1}


def _write_npy(path: Path, dtype: str, shape: tuple[int, ...]) -> Path:
    """A real ``.npy`` file (zeros), written without numpy."""
    header = f"{{'descr': '{_NPY[dtype]}', 'fortran_order': False, 'shape': {shape!r}, }}"
    header += " " * (63 - len(header)) + "\n"
    count = 1
    for dim in shape:
        count *= dim
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header)) + header.encode() + bytes(count * _SIZE[dtype])
    )
    return path


def _write_files(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")
    return root


@pytest.fixture
def work(tmp_path, monkeypatch, clean_env):
    """A working directory with a clean environment; imports write ``specs/`` here."""
    cwd = tmp_path / "work"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    return cwd


@pytest.fixture
def knn(work):
    """The reference pure-Python model, its example file, a config for it."""
    model = _write_files(work / "model", {"knn/__init__.py": "", "knn/model.py": _KNN_MODEL})
    _write_npy(model / "examples" / "first.npy", "float32", (4,))
    (model / "weights.bin").write_bytes(b"abc")
    config = work / "knn.yaml"
    config.write_text(_KNN_CONFIG.lstrip("\n"), encoding="utf-8")
    return {"model": model, "config": config, "work": work}


def _run(args, capsys) -> tuple[int, str, str]:
    code = main([str(a) for a in args])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _latest(work: Path, name: str = "knn-model") -> Path:
    return (work / "specs" / name / "latest").resolve()


@pytest.fixture
def run():
    """``run(args, capsys)``: the CLI in this process; returns (exit code, stdout, stderr)."""
    return _run


@pytest.fixture
def latest():
    """``latest(work, name)``: the workspace ``specs/<name>/latest`` points to."""
    return _latest


@pytest.fixture
def write_files():
    return _write_files


@pytest.fixture
def write_npy():
    return _write_npy


@pytest.fixture
def knn_config_text():
    return _KNN_CONFIG
