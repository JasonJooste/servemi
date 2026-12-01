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


def test_changed_sources_make_a_new_lock_input(tmp_path, monkeypatch):
    """A lock made from older local wheels is not reused once the sources change (MVP-D-053)."""
    request = LockRequest("pylock.toml", ("servemi-inference-runtime>=0.1.0",), "3.12", None)
    monkeypatch.setattr(lock_module, "local_sources_digest", lambda: "aaaa")
    before = lock_module.inputs_hash(
        lock_module.lock_request_inputs(request, lock_module._local(request, tmp_path))
    )
    monkeypatch.setattr(lock_module, "local_sources_digest", lambda: "bbbb")
    after = lock_module.inputs_hash(
        lock_module.lock_request_inputs(request, lock_module._local(request, tmp_path))
    )
    assert before != after
    # without local wheels the inputs are the four they always were, so published-runtime locks keep their hash
    monkeypatch.setattr(lock_module, "local_sources_digest", lambda: None)
    assert lock_module.lock_request_inputs(request, lock_module._local(request, tmp_path)) == request.inputs()


def test_a_lock_records_its_local_wheels_input_and_reads_it_back(tmp_path, monkeypatch):
    monkeypatch.setattr(lock_module, "local_sources_digest", lambda: "cafe")
    monkeypatch.setattr(lock_module, "local_wheels", lambda cache_dir: None)

    def fake_uv(args, **kwargs):
        Path(args[args.index("-o") + 1]).write_text("lock-version = '1.0'\n", encoding="utf-8")

    monkeypatch.setattr(lock_module, "run_uv", fake_uv)
    request = LockRequest("pylock.toml", ("servemi-spec==0.1.0",), "3.12", None)
    target = tmp_path / "pylock.toml"
    lock_module.resolve(request, target, tmp_path / "cache")
    assert 'local_wheels = "cafe"' in target.read_text()
    found = lock_module.lock_inputs(target)
    assert found is not None and found[1]["local_wheels"] == "cafe"
    assert found[0] == lock_module.inputs_hash(lock_module.lock_request_inputs(request, "cafe"))
    monkeypatch.setattr(lock_module, "local_sources_digest", lambda: "beef")
    assert lock_module._stale(target, request, "beef") == [
        f"stale lock: local_wheels changed (was 'cafe', now 'beef'): {target}"
    ]
