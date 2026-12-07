"""The lock stage (R-FUNC-PKG-015, MVP-D-019): reuse, ``--lock`` and staleness, offline."""

from __future__ import annotations

import tomllib

from servemi.interfaces import LockRequest
from servemi.packaging.lock import inputs_hash, lock_inputs, lock_project


def package(run, capsys, imported, *args):
    return run(["package", "python", imported, *args], capsys)


def latest_run(work):
    return (work / "packages" / "knn-model" / "python" / "latest").resolve()


def test_the_lock_records_its_inputs_and_their_hash(work, imported, fake, run, capsys):
    assert package(run, capsys, imported)[0] == 0
    lock = tomllib.loads((latest_run(work) / "pylock.toml").read_text())
    table = lock["tool"]["servemi"]
    assert table["inputs"] == {
        "dependencies": ["numpy>=1.26"],
        "python": "3.12.0",
        "platform": "x86_64-manylinux_2_28",
    }
    request = LockRequest("pylock.toml", ("numpy>=1.26",), "3.12.0", None)
    assert table["inputs_hash"] == inputs_hash(request.inputs())


def test_the_hash_is_over_the_canonical_json_of_the_four_inputs():
    request = LockRequest("pylock.toml", ("a>=1",), "3.12.0", "https://example.org/cpu")
    import hashlib

    import rfc8785

    expected = hashlib.sha256(
        rfc8785.dumps(
            {
                "dependencies": ["a>=1"],
                "python": "3.12.0",
                "index": "https://example.org/cpu",
                "platform": "x86_64-manylinux_2_28",
            }
        )
    ).hexdigest()
    assert inputs_hash(request.inputs()) == expected


def test_a_second_run_reuses_the_lock_without_resolving(work, imported, fake, run, capsys):
    assert package(run, capsys, imported)[0] == 0
    assert len(fake.resolved) == 1
    first = latest_run(work)
    assert package(run, capsys, imported)[0] == 0
    assert len(fake.resolved) == 1  # nothing was resolved the second time
    assert (latest_run(work) / "pylock.toml").read_bytes() == (first / "pylock.toml").read_bytes()
    assert latest_run(work) != first


def test_a_changed_input_resolves_again(work, imported, fake, run, capsys, monkeypatch):
    assert package(run, capsys, imported)[0] == 0
    monkeypatch.setattr(
        fake.packager,
        "lock_requests",
        lambda self, spec, config: [LockRequest("pylock.toml", ("numpy>=1.27",), "3.12.0", None)],
    )
    assert package(run, capsys, imported)[0] == 0
    assert len(fake.resolved) == 2


def test_lock_flag_with_a_matching_hash_is_used(work, imported, fake, run, capsys):
    assert package(run, capsys, imported)[0] == 0
    kept = work / "kept.toml"
    kept.write_bytes((latest_run(work) / "pylock.toml").read_bytes())
    for earlier in (work / "packages" / "knn-model").glob("python/*/pylock.toml"):
        earlier.unlink()
    assert package(run, capsys, imported, "--lock", kept)[0] == 0
    assert len(fake.resolved) == 1
    assert lock_inputs(latest_run(work) / "pylock.toml") == lock_inputs(kept)


def test_lock_flag_with_other_inputs_is_stale_and_says_which(work, imported, fake, run, capsys):
    assert package(run, capsys, imported)[0] == 0
    from servemi.packaging.lock import _table

    other = LockRequest("pylock.toml", ("numpy>=1.20",), "3.12.0", None)
    kept = work / "kept.toml"
    kept.write_text("lock-version = '1.0'\n" + _table(other, inputs_hash(other.inputs())))
    code, _, err = package(run, capsys, imported, "--lock", kept)
    assert code == 2
    assert "stale lock: dependencies changed" in err and "numpy>=1.20" in err


def test_a_lock_without_servemi_inputs_is_stale(work, imported, fake, run, capsys):
    kept = work / "plain.toml"
    kept.write_text("lock-version = '1.0'\n")
    code, _, err = package(run, capsys, imported, "--lock", kept)
    assert code == 2
    assert "has no consistent [tool.servemi] table" in err


def test_the_uv_version_is_not_an_input(work, imported, fake, run, capsys):
    assert package(run, capsys, imported)[0] == 0
    path = latest_run(work) / "pylock.toml"
    path.write_text("# a different uv\n" + path.read_text())
    assert package(run, capsys, imported)[0] == 0
    assert len(fake.resolved) == 1


def test_a_hand_edited_lock_table_is_stale(work, imported, fake, run, capsys):
    assert package(run, capsys, imported)[0] == 0
    kept = work / "kept.toml"
    kept.write_text((latest_run(work) / "pylock.toml").read_text().replace("numpy>=1.26", "numpy>=1.20"))
    code, _, err = package(run, capsys, imported, "--lock", kept)
    assert code == 2
    assert "stale lock" in err


def test_without_an_index_the_lock_project_has_only_the_dependencies():
    text = lock_project(LockRequest("pylock.toml", ("numpy>=1.26",), "3.12.0", None))
    data = tomllib.loads(text)
    assert data["project"]["dependencies"] == ["numpy>=1.26"]
    assert "tool" not in data


def test_with_an_index_only_the_index_tables_packages_come_from_it():
    """MVP-D-066: the accelerator index is explicit, so numpy and the rest come from PyPI."""
    deps = ("Torch>=2.4", "torchvision[extra]>=0.19", "numpy>=2.0")
    text = lock_project(LockRequest("pylock.toml", deps, "3.12.0", "https://example.org/cpu"))
    data = tomllib.loads(text)
    assert data["project"]["dependencies"] == list(deps)
    assert data["tool"]["uv"]["index"] == [
        {"name": "accelerator", "url": "https://example.org/cpu", "explicit": True}
    ]
    assert data["tool"]["uv"]["sources"] == {
        "torch": {"index": "accelerator"},
        "torchvision": {"index": "accelerator"},
    }
