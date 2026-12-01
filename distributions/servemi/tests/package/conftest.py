"""Package tests: a fake packager and resolver, so that runs are tested offline."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any, ClassVar

import pytest

from servemi.interfaces import LockRequest, Sidecars, TestOutcome
from servemi.package_config import PythonConfig
from servemi.packaging import lock as lock_module


class FakePackager:
    """Writes a marker as the source and a file as the distributable; records what it was given."""

    name: ClassVar[str] = "python"
    distribution: ClassVar[str] = "servemi-package-python"
    config_model = PythonConfig
    calls: ClassVar[list[dict[str, Any]]] = []
    fail_assemble: ClassVar[bool] = False
    tested: ClassVar[list[Any]] = []
    outcome: ClassVar[Any] = None

    def config_defaults(self, spec):
        if self.name == "deb":  # what the real deb packager's defaults are (MVP-V-003)
            return {("deb", "release"): "noble", ("deb", "arch"): "amd64"}
        return {}

    def lock_requests(self, spec, config):
        return [LockRequest("pylock.toml", ("numpy>=1.26",), "3.12.0", None)]

    def generate(self, spec, workspace, config, locks, sidecars: Sidecars, out: Path) -> None:
        out.mkdir(parents=True)
        (out / "marker.txt").write_text(f"{config.package.name} {config.package.version}\n")
        (out / "spec-provenance.yaml").write_bytes(sidecars.spec.read_bytes())
        self.calls.append({"config": config, "locks": dict(locks), "sidecars": sidecars})

    def assemble(self, src: Path, dist: Path) -> list[Path]:
        if self.fail_assemble:
            raise RuntimeError("assemble failed")
        wheel = dist / "pkg-1.0.0-py3-none-any.whl"
        wheel.write_bytes(b"wheel")
        return [wheel]

    def test(self, distributable, run, *, artifact_cache=None):
        self.tested.append((distributable, run, artifact_cache))
        return self.outcome


@pytest.fixture
def fake(monkeypatch):
    """The fake packager, and a resolver that counts instead of calling uv."""
    FakePackager.calls = []
    FakePackager.fail_assemble = False
    FakePackager.tested = []
    FakePackager.outcome = TestOutcome("passed", examples=(("first", "passed"),))
    resolved: list[LockRequest] = []

    def resolve(request: LockRequest, target: Path, cache_dir: Path | None = None) -> None:
        resolved.append(request)
        local = lock_module._local(request, cache_dir)
        digest = lock_module.inputs_hash(lock_module.lock_request_inputs(request, local))
        target.write_text(
            "lock-version = '1.0'\n" + lock_module._table(request, digest, local), encoding="utf-8"
        )

    monkeypatch.setattr("servemi.packaging.pipeline.load_packager", lambda name: FakePackager())
    monkeypatch.setattr("servemi.packaging.testing.load_packager", lambda name: FakePackager())
    monkeypatch.setattr(lock_module, "resolve", resolve)
    return SimpleNamespace(resolved=resolved, packager=FakePackager)


@pytest.fixture
def imported(knn, run, capsys):
    """An imported knn model: the spec workspace to package."""
    code, _, err = run(["import", "python", knn["model"], "--config", knn["config"]], capsys)
    assert code == 0, err
    return (knn["work"] / "specs" / "knn-model" / "latest").resolve()
