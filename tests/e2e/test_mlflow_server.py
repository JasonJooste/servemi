"""MLflow models on a real tracking server (MVP-D-067, R-FUNC-IMP-020): needs ``uv`` and the network.

A loopback MLflow 3 server holds the reference tensor model twice: logged by an MLflow 3 client (a
logged model, ``models:/m-<id>``) and by an MLflow 2 client (the run's own artifacts). Every
reference form imports, and the URLs the spec records give the files it checksummed.
"""

from __future__ import annotations

import hashlib
import json
import os
import socket
import subprocess
import time
import urllib.request

import pytest

from servemi_spec.yamlconf import load_yaml_file, to_plain

SERVER = "mlflow==3.18.0"
CLIENTS = {3: "mlflow-skinny==3.18.0", 2: "mlflow-skinny==2.22.5"}

LOG = """
import json, sys

import mlflow.pyfunc
import numpy as np
from mlflow.models import ModelSignature
from mlflow.types import ParamSchema, ParamSpec, Schema, TensorSpec


class Scaler(mlflow.pyfunc.PythonModel):
    def predict(self, context, model_input, params=None):
        factor = float((params or {}).get("factor", 1.0))
        return (np.asarray(model_input["left"]) + np.asarray(model_input["right"])) * factor


signature = ModelSignature(
    inputs=Schema([TensorSpec(np.dtype("float32"), (-1, 3), "left"), TensorSpec(np.dtype("float32"), (-1, 3), "right")]),
    outputs=Schema([TensorSpec(np.dtype("float32"), (-1, 3))]),
    params=ParamSchema([ParamSpec("factor", "double", 1.0)]),
)
major, name = int(sys.argv[1]), sys.argv[2]
where = {"name": "model"} if major == 3 else {"artifact_path": "model"}
with mlflow.start_run() as run:
    info = mlflow.pyfunc.log_model(
        python_model=Scaler(), signature=signature, pip_requirements=["numpy>=1.26"],
        registered_model_name=name, **where,
    )
print(json.dumps({"run_id": run.info.run_id, "model_id": getattr(info, "model_id", None)}))
"""

CONFIG = """
metadata: {name: scaler, version: 1.0.0, description: Adds., authors: [{name: Ada}], license: MIT, source: "https://example.org/s"}
environment: {python: ">=3.12,<3.13"}
examples:
  - request:
      inputs:
        left: {type: numpy, dtype: float32, shape: [3], value: [1, 2, 3]}
        right: {type: numpy, dtype: float32, shape: [3], value: [4, 5, 6]}
      parameters: {factor: 2.0}
    response:
      outputs:
        predictions: {type: numpy, dtype: float32, shape: [3], value: [10, 14, 18]}
"""


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    """``(tracking URI, {reference name: reference})`` of a loopback MLflow 3 server with both layouts."""
    root = tmp_path_factory.mktemp("mlflow-server")
    uri = f"http://127.0.0.1:{_free_port()}"
    port = uri.rsplit(":", 1)[1]
    process = subprocess.Popen(
        ["uv", "run", "--no-project", "--python", "3.12", "--with", SERVER, "mlflow", "server"]
        + ["--host", "127.0.0.1", "--port", port, "--backend-store-uri", f"sqlite:///{root / 'mlflow.db'}"]
        + ["--artifacts-destination", str(root / "artifacts")],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.monotonic() + 300
        while True:
            try:
                urllib.request.urlopen(f"{uri}/health", timeout=5).read()
                break
            except OSError:
                if time.monotonic() > deadline or process.poll() is not None:
                    pytest.fail("the MLflow server did not start")
                time.sleep(2)
        script = root / "log.py"
        script.write_text(LOG, encoding="utf-8")
        logged = {}
        for major, client in CLIENTS.items():
            done = subprocess.run(
                ["uv", "run", "--no-project", "--python", "3.12", "--with", client]
                + ["--with", "numpy", "--with", "pandas", "--with", "cloudpickle"]
                + ["python", str(script), str(major), f"scaler{major}"],
                env={**os.environ, "MLFLOW_TRACKING_URI": uri},
                capture_output=True,
                text=True,
                check=True,
            )
            logged[major] = json.loads(done.stdout.strip().splitlines()[-1])
        refs = {
            "mlflow 3 run": f"runs:/{logged[3]['run_id']}/model",
            "mlflow 3 version": "models:/scaler3/1",
            "mlflow 3 logged model": f"models:/{logged[3]['model_id']}",
            "mlflow 2 run": f"runs:/{logged[2]['run_id']}/model",
            "mlflow 2 version": "models:/scaler2/1",
        }
        yield uri, refs
    finally:
        process.terminate()
        process.wait(timeout=30)


@pytest.mark.parametrize(
    "form", ["mlflow 3 run", "mlflow 3 version", "mlflow 3 logged model", "mlflow 2 run", "mlflow 2 version"]
)
def test_every_reference_form_imports_with_urls_that_give_the_files(work, server, form):
    uri, refs = server
    work.env["MLFLOW_TRACKING_URI"] = uri
    config = work.root / "config.yaml"
    config.write_text(CONFIG, encoding="utf-8")
    done = work.servemi("import", "mlflow", refs[form], "--config", config)
    assert done.returncode == 0, done.stderr
    spec_dir = next((work.root / "specs" / "scaler").glob("2*"))
    spec = to_plain(load_yaml_file(spec_dir / "spec.yaml"))
    files = spec["artifacts"]["mlflow_model"]["files"]
    assert {"MLmodel", "python_model.pkl"} <= set(files)
    for entry in files.values():  # what a package's fetch downloads
        data = urllib.request.urlopen(entry["source"], timeout=60).read()
        assert hashlib.sha256(data).hexdigest() == entry["sha256"]


def test_a_logged_model_packages_and_passes_its_example(work, server):
    uri, refs = server
    work.env["MLFLOW_TRACKING_URI"] = uri
    config = work.root / "config.yaml"
    config.write_text(CONFIG, encoding="utf-8")
    done = work.servemi(
        "import-and-package", "mlflow", "python", refs["mlflow 3 version"], "--config", config,
        "--environment.dependencies", "[mlflow-skinny==3.18.0, numpy>=1.26, pandas>=2.1, cloudpickle>=3]",
    )  # fmt: skip
    assert done.returncode == 0, done.stdout + done.stderr
    assert "servemi_model_scaler-1.0.0-py3-none-any.whl: passed" in done.stdout
