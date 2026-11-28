"""End-to-end fixtures: the real ``servemi`` command in a subprocess, uv and the network (when needed)."""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

MODEL = """
from pydantic import BaseModel


class Out(BaseModel):
    echo: str


class Model:
    def predict(self, text: str) -> Out:
        return Out(echo=text.upper())
"""

CONFIG = """
metadata:
  name: shout
  version: 1.0.0
  description: Shouts.
  authors: [{{name: Ada}}]
  license: MIT
  source: https://example.org/m
environment:
  python: ">=3.11"
  dependencies: []
artifacts: {{}}
examples:
  - request: {{inputs: {{text: hi}}, parameters: {{}}}}
    response: {{outputs: {{echo: {expected}}}}}
"""


@dataclass
class Workdir:
    root: Path
    env: dict[str, str]

    def servemi(self, *args: str | Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "servemi", *map(str, args)],
            cwd=self.root,
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )

    def write_model(self, expected: str = "HI") -> tuple[Path, Path]:
        model = self.root / "model"
        model.mkdir(exist_ok=True)
        (model / "m.py").write_text(MODEL, encoding="utf-8")
        config = self.root / "config.yaml"
        config.write_text(CONFIG.format(expected=expected), encoding="utf-8")
        return model, config

    def runs(self, packager: str = "python") -> list[Path]:
        parent = self.root / "packages" / "shout" / packager
        return sorted(p for p in parent.iterdir() if p.name != "latest") if parent.is_dir() else []


@pytest.fixture(scope="session")
def wheels(tmp_path_factory):
    """A directory with the wheels of the runtime library and the spec library (not on an index yet).

    A generated package requires ``servemi-inference-runtime``; ``UV_FIND_LINKS`` lets ``uv`` find it
    here when it locks, installs and tests the package.
    """
    out = tmp_path_factory.mktemp("wheels")
    for distribution in ("servemi-spec", "servemi-inference-runtime"):
        source = Path(__file__).resolve().parents[2] / "distributions" / distribution
        subprocess.run(
            ["uv", "build", "--wheel", "--out-dir", str(out), str(source)], check=True, capture_output=True
        )
    return out


@pytest.fixture
def work(tmp_path, wheels):
    """A working directory whose ServeMI settings, caches and XDG directories are all its own."""
    root = tmp_path / "work"
    root.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SERVEMI__", "XDG_"))}
    env.update(HOME=str(tmp_path / "home"), XDG_CACHE_HOME=str(tmp_path / "cache"))
    env["XDG_CONFIG_HOME"] = str(tmp_path / "config")
    env["XDG_DATA_HOME"] = str(tmp_path / "data")
    env["UV_FIND_LINKS"] = str(wheels)
    return Workdir(root, env)
