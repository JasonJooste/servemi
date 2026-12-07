#!/usr/bin/env python3
"""The two CI checks that need a machine of their own (R-FUNC-PKG-003, R-REL-003).

``digest``: packages a small model and prints the ``source_hash`` of the generated ``src/``; CI runs it
on two runners and compares the lines.

``offline``: packages the model, installs the wheel into a new environment, runs ``fetch``, then runs
``predict``, ``serve --stdio`` and ``test`` in a network namespace with no network (``sudo unshare -n``).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

MODEL = """\
from pydantic import BaseModel


class Out(BaseModel):
    echo: str


class Model:
    def predict(self, text: str) -> Out:
        return Out(echo=text.upper())
"""

CONFIG = """\
metadata:
  name: shout
  version: 1.0.0
  description: Shouts.
  authors: [{name: Ada}]
  license: MIT
  source: https://example.org/m
environment:
  python: ">=3.11"
  dependencies: []
artifacts: {}
examples:
  - request: {inputs: {text: hi}, parameters: {}}
    response: {outputs: {echo: HI}}
"""


def run(*command: str | Path, cwd: Path, check: bool = True, **kwargs):
    done = subprocess.run(list(map(str, command)), cwd=cwd, text=True, check=False, **kwargs)
    if check and done.returncode != 0:
        raise SystemExit(f"{command[0]} failed with {done.returncode}")
    return done


def use_local_wheels(root: Path) -> None:
    """Until the runtime and the spec library are on an index, ``uv`` finds their wheels here (MVP-D-050).

    The lock names the wheels by path, so the directory is the same in every run: a temporary one
    would give each run its own lock, and so its own source (R-FUNC-PKG-003)."""
    out = Path(tempfile.gettempdir()) / "servemi-ci-wheels"
    shutil.rmtree(out, ignore_errors=True)
    here = Path(__file__).resolve().parents[1] / "distributions"
    for name in ("servemi-spec", "servemi-inference-runtime"):
        run("uv", "build", "--wheel", "--out-dir", out, here / name, cwd=root)
    os.environ["UV_FIND_LINKS"] = str(out)


def package(root: Path) -> Path:
    use_local_wheels(root)
    (root / "model").mkdir()
    (root / "model" / "m.py").write_text(MODEL, encoding="utf-8")
    (root / "config.yaml").write_text(CONFIG, encoding="utf-8")
    servemi = [sys.executable, "-m", "servemi"]
    run(*servemi, "import", "python", "./model", "--config", "config.yaml", cwd=root)
    run(*servemi, "package", "python", "specs/shout/latest", cwd=root)
    return root / "packages" / "shout" / "python" / "latest"


def digest() -> int:
    from servemi_package_python.generate import source_hash

    with tempfile.TemporaryDirectory() as tmp:
        print(source_hash(package(Path(tmp)).resolve() / "src"))
    return 0


def offline() -> int:
    # The steps run as root under ``sudo unshare``: no bytecode, which root would write into the
    # environment where the runner's user could not delete it.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        wheel = next((package(root).resolve() / "dist").glob("*.whl"))
        run("uv", "venv", "venv", cwd=root)
        python = root / "venv" / "bin" / "python"
        run("uv", "pip", "install", "--python", python, wheel, cwd=root)
        command = root / "venv" / "bin" / "servemi-model-shout"
        run(command, "fetch", cwd=root)
        env = {**os.environ, "HOME": str(root / "home"), "PYTHONDONTWRITEBYTECODE": "1"}
        request = root / "request.json"
        request.write_text('{"inputs": {"text": "hi"}, "parameters": {}}', encoding="utf-8")
        # CI has passwordless sudo; SERVEMI_CI_NO_NETNS=1 runs the same steps without the namespace
        isolated = [] if os.environ.get("SERVEMI_CI_NO_NETNS") else ["sudo", "-E", "unshare", "--net"]
        answer = run(*isolated, command, "predict", "--input-json", request, cwd=root, env=env, stdout=-1)
        if '"HI"' not in answer.stdout:
            raise SystemExit(f"unexpected answer offline: {answer.stdout}")
        run(*isolated, command, "test", cwd=root, env=env)
        done = run(*isolated, command, "serve", "--stdio", cwd=root, env=env, input="", stdout=-1)
        if "ready" not in done.stdout:
            raise SystemExit("serve --stdio sent no ready frame offline")
    return 0


if __name__ == "__main__":
    sys.exit({"digest": digest, "offline": offline}[sys.argv[1]]())
