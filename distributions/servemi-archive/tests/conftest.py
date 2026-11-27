"""Fixtures: a package run holding a wheel, its test result and a package config with a valid integrity block."""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

import pytest

from servemi_spec import spec_hash
from servemi_spec._runtime.yamlconf import dump_yaml

DATA = b"model weights"
DIGEST = hashlib.sha256(DATA).hexdigest()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def make_run(tmp_path):
    """``make_run(sources=[...], status="passed")`` -> the wheel in ``<tmp>/runN/dist/``."""
    counter = iter(range(1000))

    def make(*, name="knn_model", sources=None, status="passed", result=True, manifest=True, bundled=False):
        run = tmp_path / f"run{next(counter)}"
        (run / "dist").mkdir(parents=True)
        config = {"package": {"name": name}, "archive": "file:///x"}
        config["integrity"] = {"package_config": spec_hash(config)}
        (run / "package-config.yaml").write_text(dump_yaml(config), encoding="utf-8")
        wheel = run / "dist" / f"{name}-1.0.0-py3-none-any.whl"
        files = {
            f"{name}-1.0.0.dist-info/METADATA": f"Metadata-Version: 2.1\nName: {name}\nVersion: 1.0.0\nRequires-Python: >=3.11\n\nbody\n",
        }
        if manifest:
            entry = (
                {"kind": "bundled", "path": "x", "sha256": "0" * 64, "size": 1}
                if bundled
                else {
                    "kind": "file",
                    "filename": "w.bin",
                    "sha256": DIGEST,
                    "size": len(DATA),
                    "sources": sources
                    if sources is not None
                    else ["https://example.org/w.bin", f"file:///a/artifacts/sha256/{DIGEST}"],
                }
            )
            files[f"{name}/_manifest.json"] = json.dumps({"artifacts": {"weights": entry}})
        with zipfile.ZipFile(wheel, "w") as archive:
            for path, text in files.items():
                archive.writestr(path, text)
        if result:
            entry = {
                "distributable": wheel.name,
                "sha256": sha(wheel),
                "status": status,
                "reason": None,
                "examples": [],
            }
            (run / "test-result.yaml").write_text(dump_yaml({"results": [entry]}), encoding="utf-8")
        return wheel

    return make


@pytest.fixture
def make_deb(make_run):
    """``make_deb(**make_run options)`` -> a tested deb beside the run's wheel; needs ``dpkg-deb``."""
    import shutil
    import subprocess

    from servemi_spec._runtime.yamlconf import load_yaml_file, to_plain

    if shutil.which("dpkg-deb") is None:
        pytest.skip("dpkg-deb is not installed")

    def make(*, keep_wheel=True, **options):
        wheel = make_run(**options)
        run = wheel.parent.parent
        tree = run / "tree"
        (tree / "DEBIAN").mkdir(parents=True)
        (tree / "DEBIAN" / "control").write_text(
            "Package: knn-model\nVersion: 1.0.0\nArchitecture: amd64\nMaintainer: Ada <a@example.org>\n"
            "Description: A model\n"
        )
        deb = run / "dist" / "knn-model_1.0.0_amd64.deb"
        subprocess.run(
            ["dpkg-deb", "--build", "--root-owner-group", str(tree), str(deb)],
            check=True,
            capture_output=True,
        )
        if options.get("result", True):
            path = run / "test-result.yaml"
            results = to_plain(load_yaml_file(path))["results"] if path.is_file() else []
            results.append(
                {
                    "distributable": deb.name,
                    "sha256": sha(deb),
                    "status": options.get("status", "passed"),
                    "reason": None,
                    "examples": [],
                }
            )
            path.write_text(dump_yaml({"results": results}), encoding="utf-8")
        if not keep_wheel:
            wheel.unlink()
        return deb

    return make


@pytest.fixture
def fetcher():
    """A fake download that serves ``DATA`` for ``https://example.org/`` and records its calls."""
    calls: list[str] = []

    def fetch(url: str, target: Path) -> None:
        calls.append(url)
        if not url.startswith("https://example.org/"):
            raise OSError("unreachable")
        target.write_bytes(DATA)

    fetch.calls = calls
    return fetch


@pytest.fixture
def blob():
    """The artifact's bytes and sha256."""
    return DATA, DIGEST
