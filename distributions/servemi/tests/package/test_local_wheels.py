"""MVP-D-053, a stopgap: ServeMI's own distributions are found as local wheels until they are on an index."""

from __future__ import annotations

from pathlib import Path

import pytest

from servemi.interfaces import LockRequest
from servemi.packaging import local_wheels as module
from servemi.packaging import lock as lock_module


@pytest.mark.parametrize(
    ("dependencies", "needed"),
    [
        (["numpy>=1.26", "servemi-inference-runtime>=0.1.0"], True),
        (["Servemi_Spec==0.1.0"], True),
        (["servemi-inference-runtime [extra] ; python_version >= '3.11'"], True),
        (["numpy>=1.26", "servemi-other>=1"], False),
        ([], False),
    ],
)
def test_only_servemis_own_distributions_need_local_wheels(dependencies, needed):
    assert module.needs_local_wheels(dependencies) is needed


def test_an_explicit_uv_find_links_wins(tmp_path, monkeypatch):
    monkeypatch.setenv("UV_FIND_LINKS", str(tmp_path / "mine"))
    assert module.local_wheels(tmp_path / "cache") is None


def test_an_installation_without_a_source_tree_adds_nothing(tmp_path, monkeypatch):
    monkeypatch.delenv("UV_FIND_LINKS", raising=False)
    monkeypatch.setattr(module, "_source_tree", lambda name: None)
    assert module.local_wheels(tmp_path / "cache") is None


def test_wheels_are_built_once_per_source(tmp_path, monkeypatch):
    """Built from the checkout this test runs in, then reused while the sources don't change."""
    monkeypatch.delenv("UV_FIND_LINKS", raising=False)
    if any(module._source_tree(name) is None for name in module.LOCAL_DISTRIBUTIONS):
        pytest.skip("ServeMI's distributions are not installed from a source tree")
    built = module.local_wheels(tmp_path / "cache")
    assert built is not None and built.parent == tmp_path / "cache" / "local-wheels"
    names = sorted(p.name.split("-")[0] for p in built.glob("*.whl"))
    assert names == ["servemi_inference_runtime", "servemi_spec"]
    assert not list(built.parent.glob(".building-*"))
    calls = []
    monkeypatch.setattr(module, "run_uv", lambda args, **kw: calls.append(args))
    assert module.local_wheels(tmp_path / "cache") == built
    assert calls == []


def test_the_lock_passes_the_local_wheels_to_uv(tmp_path, monkeypatch):
    wheels = tmp_path / "wheels"
    monkeypatch.setattr(lock_module, "local_wheels", lambda cache_dir: wheels)
    seen: list[list[str]] = []

    def fake_uv(args, **kwargs):
        seen.append(list(args))
        Path(args[args.index("-o") + 1]).write_text("lock-version = '1.0'\n", encoding="utf-8")

    monkeypatch.setattr(lock_module, "run_uv", fake_uv)
    request = LockRequest("pylock.toml", ("numpy>=1.26", "servemi-inference-runtime>=0.1.0"), "3.12", None)
    lock_module.resolve(request, tmp_path / "pylock.toml", tmp_path / "cache")
    assert seen[0][-2:] == ["--find-links", str(wheels)]
    seen.clear()
    plain = LockRequest("pylock.toml", ("numpy>=1.26",), "3.12", None)
    lock_module.resolve(plain, tmp_path / "pylock.toml", tmp_path / "cache")
    assert "--find-links" not in seen[0]
