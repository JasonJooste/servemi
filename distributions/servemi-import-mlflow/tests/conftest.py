"""Fixtures: a clean working directory, the committed reference models, a fake tracking server."""

from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from servemi.cli import main

REFERENCE = Path(__file__).parents[3] / "tests" / "reference" / "mlflow"


@pytest.fixture
def reference():
    """``reference("ref-mlflow-tensor")``: the committed model directory."""
    return lambda name: REFERENCE / name


@pytest.fixture
def work(tmp_path, monkeypatch):
    """A working directory with no ServeMI or MLflow variables and XDG directories of its own."""
    for name in list(os.environ):
        if name.startswith(("SERVEMI__", "XDG_", "MLFLOW_")):
            monkeypatch.delenv(name)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    cwd = tmp_path / "work"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    return cwd


@pytest.fixture
def run(work, capsys):
    """``run(*args)``: the CLI in this process; returns (exit code, stdout, stderr)."""

    def call(*args):
        code = main([str(a) for a in args])
        captured = capsys.readouterr()
        return code, captured.out, captured.err

    return call


@pytest.fixture
def config(work):
    def write(text: str, name: str = "config.yaml") -> Path:
        path = work / name
        path.write_text(text.lstrip("\n"), encoding="utf-8")
        return path

    return write


@pytest.fixture
def tracking(monkeypatch, reference):
    """A tracking server on loopback holding the tensor model twice: in MLflow 2's layout, as run
    ``r1``'s artifacts under ``model``, and in MLflow 3's, as logged model ``m-abc`` named ``model``
    that run ``r3`` produced. Registered model ``scaler`` has version 3 (source ``runs:/r1/model``),
    4 (MLflow 2's artifact URI of that run) and 5 (``models:/m-abc``). Returns the requests it
    answered."""
    model = reference("ref-mlflow-tensor")
    files = {f"model/{p.relative_to(model).as_posix()}": p for p in model.rglob("*") if p.is_file()}
    requests: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, body: bytes, status: int = 200):
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802
            url = urlparse(self.path)
            query = {k: v[0] for k, v in parse_qs(url.query).items()}
            requests.append(self.path)
            if url.path == "/api/2.0/mlflow/artifacts/list" and query.get("run_id") == "r1":
                prefix = query.get("path", "")
                names = [n for n in files if n.startswith(f"{prefix}/")]
                entries = []
                for name in names:
                    rest = name[len(prefix) + 1 :]
                    entries.append({"path": name, "is_dir": False, "file_size": files[name].stat().st_size})
                    assert "/" not in rest
                return self._send(json.dumps({"files": entries}).encode())
            if url.path == "/api/2.0/mlflow/model-versions/get" and query.get("name") == "scaler":
                versions = {
                    "3": {"source": "runs:/r1/model", "run_id": "r1"},
                    "4": {"source": "mlflow-artifacts:/1/r1/artifacts/model", "run_id": "r1"},
                    "5": {"source": "models:/m-abc", "run_id": "r3"},
                }
                found = versions.get(query.get("version", ""))
                return self._send(json.dumps({"model_version": found} if found else {}).encode())
            if url.path == "/api/2.0/mlflow/model-versions/get":
                return self._send(b"{}")
            if url.path == "/api/2.0/mlflow/artifacts/list":
                return self._send(b"{}")  # r3 keeps no artifacts of its own
            if url.path == "/api/2.0/mlflow/runs/get":
                outputs = (
                    {"model_outputs": [{"model_id": "m-abc", "step": 0}]} if query["run_id"] == "r3" else {}
                )
                return self._send(json.dumps({"run": {"info": {}, "outputs": outputs}}).encode())
            if url.path == "/api/2.0/mlflow/logged-models/m-abc":
                return self._send(
                    json.dumps({"model": {"info": {"model_id": "m-abc", "name": "model"}}}).encode()
                )
            if url.path == "/api/2.0/mlflow/logged-models/m-abc/artifacts/directories":
                entries = [{"path": n.removeprefix("model/"), "is_dir": False} for n in files]
                return self._send(json.dumps({"files": entries}).encode())
            if url.path == "/ajax-api/2.0/mlflow/logged-models/m-abc/artifacts/files":
                name = f"model/{query.get('artifact_file_path', '')}"
                if name in files:
                    return self._send(files[name].read_bytes())
            if url.path == "/get-artifact" and query.get("run_id") == "r1" and query.get("path") in files:
                return self._send(files[query["path"]].read_bytes())
            self._send(b"{}", 404)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("MLFLOW_TRACKING_URI", f"http://127.0.0.1:{server.server_address[1]}")
    yield requests
    server.shutdown()
