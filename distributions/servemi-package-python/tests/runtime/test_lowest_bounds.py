"""A generated package still works with the libraries at the lower bounds it asks for (MVP-D-049).

The ranges the generated code pins have no upper bound, so the lowest one is the version it was written
for. Each test installs the package into a fresh environment with ``uv``'s ``lowest-direct`` resolution
(every direct requirement at its lower bound) and runs it there. They need ``uv`` and the package index.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

import pytest

#: Libraries with compiled code: the lowest version with a wheel for this Python, never a build from source.
NO_BUILD = [a for name in ("numpy", "pandas", "pydantic-core") for a in ("--only-binary", name)]

pytestmark = pytest.mark.skipif(shutil.which("uv") is None, reason="needs uv")


@pytest.fixture
def at_lowest(tmp_path):
    """``at_lowest(built)``: a function running the built package's CLI in a lowest-bounds environment."""

    def install(built):
        venv = tmp_path / f"venv-{built.name}"
        uv = shutil.which("uv")
        subprocess.run(
            [uv, "venv", "--python", os.environ.get("SERVEMI_LOWEST_PYTHON", sys.executable), str(venv)],
            check=True,
            capture_output=True,
        )
        python = venv / "bin" / "python"
        done = subprocess.run(
            [
                uv,
                "pip",
                "install",
                "--python",
                str(python),
                "--resolution",
                "lowest-direct",
                *NO_BUILD,
                str(built.root),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert done.returncode == 0, done.stderr

        def run(*args: str, stdin: str) -> subprocess.CompletedProcess:
            env = {k: v for k, v in built.env.items() if k != "PYTHONPATH"}
            return subprocess.run(
                [str(python), "-m", built.module, *args],
                input=stdin.encode(),
                capture_output=True,
                env=env,
                check=False,
                timeout=120,
            )

        return run

    return install


def test_a_python_model_runs_at_the_lowest_bounds(echo, at_lowest):
    run = at_lowest(echo)("predict", stdin='{"inputs": {"text": "ab"}, "parameters": {"times": 3}}')
    assert run.returncode == 0, run.stderr.decode()
    assert json.loads(run.stdout) == {"outputs": {"echo": "ababab", "length": 2}}


def test_a_tensor_model_runs_at_the_lowest_bounds(tensor, at_lowest):
    def value(shape, data):
        return {"dtype": "float32", "shape": shape, "data": data}

    body = {
        "inputs": {"x": value([2, 2], [1, 2, 3, 4]), "bias": value([2], [0.5, 0.25])},
        "parameters": {"factor": 2},
    }
    run = at_lowest(tensor)("predict", stdin=json.dumps(body))
    assert run.returncode == 0, run.stderr.decode()
    assert json.loads(run.stdout)["outputs"]["y"]["data"] == [2.5, 4.25, 6.5, 8.25]


def test_a_table_model_runs_at_the_lowest_bounds(table, at_lowest):
    row = {
        "age": 31,
        "city": "Oslo",
        "seen": "2026-11-26",
        "updated": "2026-11-26T10:02:11+00:00",
        "active": True,
    }
    run = at_lowest(table)("predict", stdin=json.dumps({"inputs": {"customers": row}}))
    assert run.returncode == 0, run.stderr.decode()
    assert "outputs" in json.loads(run.stdout)


def test_the_lowest_bounds_still_reject_a_bad_table_row(table, at_lowest):
    run = at_lowest(table)("predict", stdin=json.dumps({"inputs": {"customers": {"age": "x"}}}))
    assert run.returncode == 2, run.stderr.decode()
    assert json.loads(run.stdout)["error"]["code"] == "invalid_input"
