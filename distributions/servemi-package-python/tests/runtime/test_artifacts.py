"""Artifacts: fetch, verification, sources, local replacements (R-FUNC-INF-007, -008, -011, -014, R-SEC-001, R-REL-002)."""

from __future__ import annotations

import hashlib
import json
import shutil

PREDICT = '{"inputs": {"text": "t"}}'


def cache_dir(built):
    return built.home / "cache" / built.name / "1.0.0"


def test_predict_without_fetch_exits_4_naming_the_artifact_and_the_command(artifacts):
    run = artifacts.cli("predict", stdin=PREDICT)
    assert run.returncode == 4
    message = json.loads(run.stdout)["error"]["message"]
    assert "artifact weights is missing" in message and "run `rt-art fetch`" in message
    assert "artifact extra/MLmodel is missing" in message
    assert "labels" not in message  # the bundled file is in the package


def test_fetch_downloads_verifies_and_then_predict_works(artifacts):
    fetched = artifacts.cli("fetch")
    assert fetched.returncode == 0, fetched.stderr.decode()
    assert (cache_dir(artifacts) / "weights" / "weights").read_bytes() == b"weights"
    assert (cache_dir(artifacts) / "extra" / "model.bin").is_file()
    run = artifacts.cli("predict", stdin=PREDICT)
    assert run.returncode == 0, run.stderr.decode()
    assert json.loads(run.stdout) == {"outputs": {"answer": "t:7:cats:MLmodel,model.bin"}}


def test_the_artifacts_directory_has_one_resolution_for_every_command(artifacts, tmp_path):
    other = tmp_path / "elsewhere"
    assert artifacts.cli("fetch", "--artifacts-dir", str(other)).returncode == 0
    assert (other / "weights" / "weights").is_file()
    sources = {
        "flag": (["--artifacts-dir", str(other)], {}),
        "env": ([], {"RT_ART__ARTIFACTS_DIR": str(other)}),
    }
    config = tmp_path / "c.yaml"
    config.write_text(f"artifacts_dir: {other}\n")
    sources["file"] = (["--config", str(config)], {})
    for args, env in sources.values():
        assert artifacts.cli(*args, "test", env=env).returncode == 0
        run = artifacts.cli(*args, "predict", stdin=PREDICT, env=env)
        assert run.returncode == 0, run.stderr.decode()
    assert artifacts.cli("test").returncode == 4  # the default directory is still empty


def test_a_flipped_byte_fails_with_exit_4_naming_the_artifact(artifacts):
    artifacts.cli("fetch")
    target = cache_dir(artifacts) / "weights" / "weights"
    target.write_bytes(b"weighTs")
    run = artifacts.cli("predict", stdin=PREDICT)
    assert run.returncode == 4
    assert "artifact weights is corrupted" in json.loads(run.stdout)["error"]["message"]


def test_a_flipped_byte_in_a_bundled_file_is_detected_too(artifacts):
    artifacts.cli("fetch")
    (artifacts.package_dir / "_bundled" / "labels").write_bytes(b'{"name": "dogs"}')
    run = artifacts.cli("predict", stdin=PREDICT)
    assert (
        run.returncode == 4 and "artifact labels is corrupted" in json.loads(run.stdout)["error"]["message"]
    )


def test_a_second_fetch_changes_nothing(artifacts):
    artifacts.cli("fetch")
    target = cache_dir(artifacts) / "weights" / "weights"
    before = target.stat().st_mtime_ns
    assert artifacts.cli("fetch").returncode == 0
    assert target.stat().st_mtime_ns == before


def test_fetch_uses_artifact_sources_first_and_logs_the_fallback(artifacts, tmp_path):
    digest = hashlib.sha256(b"weights").hexdigest()
    mirror = tmp_path / "mirror" / "sha256"
    mirror.mkdir(parents=True)
    (mirror / digest).write_bytes(b"not the weights")  # a bad mirror: falls back
    run = artifacts.cli("fetch", "--artifact-sources", f"[{(tmp_path / 'mirror').as_uri()}]")
    assert run.returncode == 0, run.stderr.decode()
    assert "trying" in run.stderr.decode()
    assert (cache_dir(artifacts) / "weights" / "weights").read_bytes() == b"weights"


def test_a_good_mirror_is_used_without_the_upstream(artifacts, tmp_path):
    digest = hashlib.sha256(b"weights").hexdigest()
    mirror = tmp_path / "mirror" / "sha256"
    mirror.mkdir(parents=True)
    (mirror / digest).write_bytes(b"weights")
    shutil.rmtree(artifacts.remote_dir)  # the upstream is gone
    # the group's files are only upstream, so only the file artifact can come from the mirror
    run = artifacts.cli("fetch", "--artifact-sources", f"[{(tmp_path / 'mirror').as_uri()}]")
    assert run.returncode == 4
    message = run.stderr.decode()
    assert "extra/MLmodel" in message and "weights" not in message.replace("extra", "")


def test_when_every_source_fails_the_error_lists_each_and_the_checksum(artifacts):
    shutil.rmtree(artifacts.remote_dir)
    run = artifacts.cli("fetch")
    assert run.returncode == 4
    text = run.stderr.decode()
    assert "sources tried" in text and "weights" in text and hashlib.sha256(b"weights").hexdigest() in text


def test_a_local_file_replaces_the_download_after_verification(artifacts, tmp_path):
    local = tmp_path / "w.bin"
    local.write_bytes(b"weights")
    group = tmp_path / "group"
    group.mkdir()
    (group / "MLmodel").write_bytes(b"flavors")
    (group / "model.bin").write_bytes(b"\x00\x01")
    shutil.rmtree(artifacts.remote_dir)
    run = artifacts.cli("fetch", "--artifact", f"weights={local}", "--artifact", f"extra={group}")
    assert run.returncode == 0, run.stderr.decode()
    assert artifacts.cli("predict", stdin=PREDICT).returncode == 0
    bad = tmp_path / "bad.bin"
    bad.write_bytes(b"weighTs")
    wrong = artifacts.cli("fetch", "--artifact", f"weights={bad}")
    assert wrong.returncode == 4 and "expected" in wrong.stderr.decode()


def test_unknown_and_bundled_artifact_names_are_refused(artifacts, tmp_path):
    local = tmp_path / "x"
    local.write_bytes(b"x")
    assert "no artifact named nope" in artifacts.cli("fetch", "--artifact", f"nope={local}").stderr.decode()
    assert "part of the package" in artifacts.cli("fetch", "--artifact", f"labels={local}").stderr.decode()


def test_nothing_needs_the_network_after_fetch(artifacts, monkeypatch):
    artifacts.cli("fetch")
    shutil.rmtree(artifacts.remote_dir)
    env = {"HTTPS_PROXY": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9"}
    for args in (["test"],):
        assert artifacts.cli(*args, env=env).returncode == 0
    assert artifacts.cli("predict", stdin=PREDICT, env=env).returncode == 0


def test_unsupported_source_schemes_are_refused(tmp_path):
    # the runtime file is importable on its own when its package is: exercise check_source directly
    import sys
    import types
    from importlib import util

    package = types.ModuleType("fakepkg")
    package.__path__ = []
    sys.modules["fakepkg"] = package
    wire = util.spec_from_file_location("fakepkg._wire", _runtime("_wire.py"))
    module = util.module_from_spec(wire)
    sys.modules["fakepkg._wire"] = module
    wire.loader.exec_module(module)
    art = util.spec_from_file_location("fakepkg._artifacts", _runtime("_artifacts.py"))
    artifacts = util.module_from_spec(art)
    sys.modules["fakepkg._artifacts"] = artifacts
    art.loader.exec_module(artifacts)
    try:
        for source in ("s3://b/k", "gs://b/k", "hf://x/y"):
            try:
                artifacts.check_source(source)
            except module.EnvironmentFailure as error:
                assert "sources are not implemented yet" in error.message
            else:
                raise AssertionError(source)
        try:
            artifacts.check_source("http://example.org/x")
        except module.EnvironmentFailure as error:
            assert "loopback" in error.message
        for ok in ("https://example.org/x", "file:///x", "http://localhost:8000/x", "http://127.0.0.1/x"):
            artifacts.check_source(ok)
    finally:
        for name in ("fakepkg", "fakepkg._wire", "fakepkg._artifacts"):
            sys.modules.pop(name, None)


def _runtime(name):
    from pathlib import Path

    import servemi_package_python

    return Path(servemi_package_python.__file__).parent / "_runtime" / name
