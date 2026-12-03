"""``servemi-archive`` with real packages (R-FUNC-REPO-005, R-FUNC-REPO-006, R-INST-002): needs ``uv`` and the index."""

from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

DATA = b"0123456789"
DIGEST = hashlib.sha256(DATA).hexdigest()

MODEL = """
from pathlib import Path

from pydantic import BaseModel


class Paths(BaseModel):
    weights: Path


class Out(BaseModel):
    size: int


class Model:
    def __init__(self, artifact_paths: Paths) -> None:
        self.size = artifact_paths.weights.stat().st_size

    def predict(self, text: str) -> Out:
        return Out(size=self.size)
"""

CONFIG = f"""
metadata: {{name: sized, version: 1.0.0, description: Sized., authors: [{{name: Ada}}], license: MIT,
  source: "https://example.org/m"}}
environment: {{python: ">=3.11", dependencies: []}}
artifacts:
  weights: {{source: "https://example.invalid/w.bin", sha256: "{DIGEST}", size: {len(DATA)}}}
examples:
  - request: {{inputs: {{text: hi}}, parameters: {{}}}}
    response: {{outputs: {{size: {len(DATA)}}}}}
"""


def run(args, env, cwd, **kw):
    return subprocess.run(
        list(map(str, args)), env=env, cwd=cwd, capture_output=True, text=True, check=False, **kw
    )


def archive_cli(work, *args):
    return run([sys.executable, "-m", "servemi_archive", *args], work.env, work.root)


def packaged(work):
    """Import and package ``sized``, whose upstream URL can't be reached; its bytes are in the cache."""
    cache = Path(work.env["XDG_CACHE_HOME"]) / "servemi" / "artifacts" / "sha256"
    cache.mkdir(parents=True)
    (cache / DIGEST).write_bytes(DATA)
    model = work.root / "model"
    model.mkdir()
    (model / "m.py").write_text(MODEL, encoding="utf-8")
    config = work.root / "config.yaml"
    config.write_text(CONFIG, encoding="utf-8")
    done = work.servemi("import-and-package", "python", "python", model, "--config", config)
    assert done.returncode == 0, done.stdout + done.stderr
    run_dir = sorted((work.root / "packages" / "sized" / "python").glob("2*"))[0]
    return next((run_dir / "dist").glob("*.whl"))


def test_a_published_package_installs_from_the_archive_and_fetches_from_the_mirror(work, tmp_path):
    wheel = packaged(work)
    archive = Path(work.env["XDG_DATA_HOME"]) / "servemi" / "archive"
    done = archive_cli(work, "publish", wheel)
    assert done.returncode == 0, done.stderr
    assert (archive / "artifacts" / "sha256" / DIGEST).read_bytes() == DATA
    assert (archive / "simple" / "servemi-model-sized" / wheel.name).is_file()

    # the upstream URL is unreachable (example.invalid): a fresh install gets the file from the mirror
    index = (archive / "simple").resolve().as_uri()
    env = dict(work.env, UV_TOOL_DIR=str(tmp_path / "tools"), UV_TOOL_BIN_DIR=str(tmp_path / "bin"))
    env["PATH"] = f"{tmp_path / 'bin'}:{work.env['PATH']}"
    env["SIZED__ARTIFACTS_DIR"] = str(tmp_path / "artifacts")
    readme = (wheel.parent.parent / "src" / "README.md").read_text()
    python = re.search(r"\[pinned\]' --python (\S+)", readme).group(1)  # the README's command
    installed = run(
        [
            "uv",
            "tool",
            "install",
            "servemi-model-sized[pinned]",
            "--python",
            python,
            "--extra-index-url",
            index,
        ],
        env,
        tmp_path,
    )
    assert installed.returncode == 0, installed.stderr
    fetched = run(["servemi-model-sized", "fetch"], env, tmp_path)
    assert fetched.returncode == 0, fetched.stderr
    assert (tmp_path / "artifacts" / "weights" / "w.bin").read_bytes() == DATA


def test_a_package_from_the_archive_installs_with_pip_into_a_project_environment(work, tmp_path):
    wheel = packaged(work)
    assert archive_cli(work, "publish", wheel).returncode == 0
    index = (Path(work.env["XDG_DATA_HOME"]) / "servemi" / "archive" / "simple").resolve().as_uri()
    venv = tmp_path / "venv"
    assert run(["uv", "venv", venv], work.env, tmp_path).returncode == 0
    done = run(
        [
            "uv",
            "pip",
            "install",
            "--python",
            venv / "bin" / "python",
            "servemi-model-sized",
            "--extra-index-url",
            index,
        ],
        work.env,
        tmp_path,
    )
    assert done.returncode == 0, done.stderr
    assert (venv / "bin" / "servemi-model-sized").is_file()


def test_an_untested_package_is_not_published(work):
    wheel = packaged(work)
    (wheel.parent.parent / "test-result.yaml").unlink()
    done = archive_cli(work, "publish", wheel)
    assert done.returncode == 2 and "has no passing test result" in done.stderr
    assert not (Path(work.env["XDG_DATA_HOME"]) / "servemi" / "archive").exists()
