"""``servemi package test``: the command around a packager's test (MVP-V-011); the real install is in tests/e2e."""

from __future__ import annotations

import hashlib

from servemi.interfaces import TestOutcome
from servemi_spec.yamlconf import load_yaml_file, to_plain


def packaged(run, capsys, imported):
    code, _, err = run(["package", "python", imported], capsys)
    assert code == 0, err
    latest = next(p for p in (imported.parent.parent.parent / "packages" / "knn-model" / "python").iterdir())
    return next(p for p in latest.parent.iterdir() if p.name != "latest")


def test_help_lists_the_commands(run, capsys):
    code, out, _ = run(["--help"], capsys)
    names = [line.split("  ")[1].strip() for line in out.splitlines() if line.startswith("  ")]
    assert names[:5] == [
        "import <importer>",
        "package <packager>",
        "package test",
        "import-and-package <importer> <packager>",
        "spec validate",
    ]
    assert "servemi-package-deb" in out and "servemi-import-python" in out


def test_a_packager_or_importer_must_be_named_first(run, capsys, tmp_path):
    code, _, err = run(["package", "--lock", "x"], capsys)
    assert code == 2 and "servemi package: name the packager first: python, deb, rest" in err
    code, _, err = run(["package", str(tmp_path)], capsys)
    assert code == 2 and "servemi package: no packager" in err
    code, _, err = run(["import-and-package", "python"], capsys)
    assert code == 2 and "name the packager first" in err


def test_a_command_named_after_a_distribution_is_the_dispatched_command(
    work, imported, fake, run, capsys, monkeypatch
):
    from servemi.cli import run_tool

    monkeypatch.setattr("sys.argv", ["servemi-package-python", str(imported)])
    assert run_tool("servemi-package-python", "package", "python") == 0
    assert fake.packager.calls
    monkeypatch.setattr("sys.argv", ["servemi-package-python", "--help"])
    assert run_tool("servemi-package-python", "package", "python") == 0
    assert "usage: servemi-package-python" in capsys.readouterr().out
    monkeypatch.setattr("sys.argv", ["servemi-package-python", "/nowhere"])
    assert run_tool("servemi-package-python", "package", "python") != 0
    assert capsys.readouterr().err.startswith("servemi-package-python: ")


def test_a_passed_test_writes_the_result_and_exits_0(work, imported, fake, run, capsys):
    run_dir = packaged(run, capsys, imported)
    wheel = next((run_dir / "dist").iterdir())
    code, out, err = run(["package", "test", wheel], capsys)
    assert code == 0, err
    assert out == f"{wheel.name}: passed\n  passed first\n"
    (entry,) = to_plain(load_yaml_file(run_dir / "test-result.yaml"))["results"]
    assert entry["sha256"] == hashlib.sha256(wheel.read_bytes()).hexdigest()
    assert entry["status"] == "passed"
    distributable, tested_run, cache = fake.packager.tested[0]
    assert distributable == wheel.resolve() and tested_run == run_dir.resolve()
    assert cache is not None  # ServeMI's cache directory (MVP-D-014)


def test_failed_and_not_tested_exit_3_and_4_and_never_0(work, imported, fake, run, capsys):
    run_dir = packaged(run, capsys, imported)
    wheel = next((run_dir / "dist").iterdir())
    fake.packager.outcome = TestOutcome("failed", examples=(("first", "failed"),), output="FAIL first\n")
    code, out, err = run(["package", "test", wheel], capsys)
    assert code == 3 and "failed" in out and "FAIL first" in err
    fake.packager.outcome = TestOutcome("not-tested", "no container runtime")
    code, out, _ = run(["package", "test", wheel], capsys)
    assert code == 4 and out == f"{wheel.name}: not-tested (no container runtime)\n"
    (entry,) = to_plain(load_yaml_file(run_dir / "test-result.yaml"))["results"]
    assert entry["status"] == "not-tested" and entry["reason"] == "no container runtime"


def test_results_for_other_files_are_kept(work, imported, fake, run, capsys):
    run_dir = packaged(run, capsys, imported)
    other = run_dir / "dist" / "other.whl"
    other.write_bytes(b"other")
    for name in (next(p for p in (run_dir / "dist").iterdir() if p != other), other, other):
        assert run(["package", "test", name], capsys)[0] == 0
    names = [r["distributable"] for r in to_plain(load_yaml_file(run_dir / "test-result.yaml"))["results"]]
    assert sorted(names) == ["other.whl", "pkg-1.0.0-py3-none-any.whl"]


def test_a_hand_edited_package_config_is_refused(work, imported, fake, run, capsys):
    run_dir = packaged(run, capsys, imported)
    config = run_dir / "package-config.yaml"
    config.write_text(config.read_text().replace("1.0.0", "2.0.0", 1))
    code, _, err = run(["package", "test", next((run_dir / "dist").iterdir())], capsys)
    assert code == 2 and "changed since it was written" in err
    assert not fake.packager.tested


def test_a_file_that_is_not_in_a_run_or_missing_is_refused(work, run, capsys, tmp_path):
    stray = tmp_path / "x.whl"
    stray.write_bytes(b"x")
    code, _, err = run(["package", "test", stray], capsys)
    assert code == 2 and "not in the dist/ of a package run" in err
    code, _, err = run(["package", "test", tmp_path / "gone.whl"], capsys)
    assert code == 2 and "no such distributable" in err


def test_the_interactive_flag_is_refused_before_the_importer_is_named(run, capsys):
    code, _, err = run(["import", "-i"], capsys)
    assert code == 2 and "interactive" in err and "name the importer" not in err
