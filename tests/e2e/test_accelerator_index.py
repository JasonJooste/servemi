"""A model with an accelerator index (MVP-D-066, R-FUNC-PKG-005, R-FUNC-PKG-015): needs ``uv``, ``openssl``
and the network.

A local HTTPS index stands in for the PyTorch one: it serves a dummy ``torch`` and, like the real
index, an old copy of a common library (``packaging`` 1.0, while ``servemi-spec`` needs 24.2 or
newer). The lock must take ``torch`` from it and everything else from PyPI.
"""

from __future__ import annotations

import functools
import hashlib
import re
import shutil
import ssl
import subprocess
import sys
import threading
import tomllib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

TORCH_VERSION = "2.99.0+cpu"

MODEL = """
from pydantic import BaseModel


class Out(BaseModel):
    echo: str


class Model:
    def predict(self, text: str) -> Out:
        import torch

        return Out(echo=f"{text.upper()} {torch.__version__}")
"""

CONFIG = """
metadata: {{name: lit, version: 1.0.0, description: Lit., authors: [{{name: Ada}}], license: MIT,
  source: "https://example.org/m"}}
environment: {{python: ">=3.11", dependencies: ["torch>=2.99"], index: "{index}"}}
artifacts: {{}}
examples:
  - request: {{inputs: {{text: hi}}, parameters: {{}}}}
    response: {{outputs: {{echo: "HI {version}"}}}}
"""

DUMMY_PROJECT = """
[project]
name = "{name}"
version = "{version}"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
"""


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002 (the base class's name)
        pass


def _wheel(tmp: Path, name: str, version: str, code: str, out: Path) -> Path:
    project = tmp / name
    (project / name).mkdir(parents=True)
    (project / "pyproject.toml").write_text(
        DUMMY_PROJECT.format(name=name, version=version), encoding="utf-8"
    )
    (project / name / "__init__.py").write_text(code, encoding="utf-8")
    subprocess.run(
        ["uv", "build", "--wheel", "--out-dir", str(out), str(project)], check=True, capture_output=True
    )
    return next(out.glob(f"{name}-*.whl"))


@pytest.fixture(scope="module")
def accelerator_index(tmp_path_factory):
    """``(url, host)`` of a PEP 503 index served over HTTPS with a self-signed certificate."""
    if shutil.which("openssl") is None:
        pytest.skip("needs openssl for the index's certificate")
    tmp = tmp_path_factory.mktemp("accelerator")
    root, files = tmp / "root", tmp / "root" / "files"
    files.mkdir(parents=True)
    wheels = [
        _wheel(tmp / "src", "torch", TORCH_VERSION, f'__version__ = "{TORCH_VERSION}"\n', files),
        _wheel(tmp / "src", "packaging", "1.0", "", files),
    ]
    for wheel in wheels:
        name = wheel.name.split("-")[0]
        digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
        page = root / "simple" / name
        page.mkdir(parents=True)
        link = f'<a href="../../files/{wheel.name}#sha256={digest}">{wheel.name}</a>'
        (page / "index.html").write_text(
            f"<!DOCTYPE html><html><body>{link}</body></html>\n", encoding="utf-8"
        )
    cert, key = tmp / "cert.pem", tmp / "key.pem"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-subj", "/CN=localhost"]
        + ["-addext", "subjectAltName=DNS:localhost", "-keyout", str(key), "-out", str(cert)],
        check=True,
        capture_output=True,
    )
    server = ThreadingHTTPServer(("localhost", 0), functools.partial(_Quiet, directory=str(root)))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    host = f"localhost:{server.server_address[1]}"
    yield f"https://{host}/simple", host
    server.shutdown()


@pytest.fixture
def lit(work, accelerator_index):
    """``lit``, imported, packaged and tested against the local accelerator index: its run directory."""
    index, host = accelerator_index
    work.env["UV_INSECURE_HOST"] = host  # the self-signed certificate
    model = work.root / "model"
    model.mkdir()
    (model / "m.py").write_text(MODEL, encoding="utf-8")
    config = work.root / "config.yaml"
    config.write_text(CONFIG.format(index=index, version=TORCH_VERSION), encoding="utf-8")
    done = work.servemi("import-and-package", "python", "python", model, "--config", config)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "servemi_model_lit-1.0.0-py3-none-any.whl: passed" in done.stdout
    return sorted((work.root / "packages" / "lit" / "python").glob("2*"))[0]


def test_the_lock_takes_torch_from_the_accelerator_index_and_the_rest_from_pypi(lit, accelerator_index):
    index, host = accelerator_index
    packages = {p["name"]: p for p in tomllib.loads((lit / "pylock.toml").read_text())["packages"]}
    assert packages["torch"]["version"] == TORCH_VERSION
    assert packages["torch"]["wheels"][0]["url"].startswith(f"https://{host}/")
    assert packages["packaging"]["version"] != "1.0"
    assert host not in packages["packaging"]["wheels"][0]["url"]


def test_the_readmes_uv_command_installs_the_pinned_versions(work, lit, accelerator_index, tmp_path):
    """The README's ``uv tool install`` command, with the package's own index (the archive) in front.

    Without ``--index-strategy unsafe-best-match`` uv takes ``packaging`` from the accelerator index
    alone, which has only 1.0.
    """
    index, _ = accelerator_index
    archive = Path(work.env["XDG_DATA_HOME"]) / "servemi" / "archive"
    wheel = next((lit / "dist").glob("*.whl"))
    published = subprocess.run(
        [sys.executable, "-m", "servemi_archive", "publish", str(wheel)],
        env=work.env,
        cwd=work.root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert published.returncode == 0, published.stderr
    readme = (lit / "src" / "README.md").read_text()
    strategy = ["--index-strategy", "unsafe-best-match"]
    python = re.search(r"\[pinned\]' --python (\S+)", readme).group(1)
    command = f"uv tool install 'servemi-model-lit[pinned]' --python {python} --extra-index-url {index}"
    assert f"{command} {' '.join(strategy)}" in readme

    env = dict(work.env, UV_TOOL_DIR=str(tmp_path / "tools"), UV_TOOL_BIN_DIR=str(tmp_path / "bin"))
    install = ["uv", "tool", "install", "servemi-model-lit[pinned]", "--python", python]
    install += ["--extra-index-url", (archive / "simple").resolve().as_uri(), "--extra-index-url", index]

    def run(*extra: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [*install, *extra], env=env, cwd=tmp_path, capture_output=True, text=True, check=False
        )

    without = run()
    assert without.returncode != 0 and "packaging" in without.stderr
    done = run(*strategy)
    assert done.returncode == 0, done.stderr
    tested = subprocess.run(  # its example expects the dummy torch's version
        [str(tmp_path / "bin" / "servemi-model-lit"), "test"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert tested.returncode == 0, tested.stdout + tested.stderr
