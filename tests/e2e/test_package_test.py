"""``servemi package test`` and ``servemi import-and-package`` (R-FUNC-PKG-016, R-FUNC-PKG-018, R-FUNC-PKG-002).

These run the real commands: they need ``uv`` and network access to the package index.
"""

from __future__ import annotations

import hashlib
import re

from servemi_spec.yamlconf import load_yaml_file, to_plain


def results(run):
    return to_plain(load_yaml_file(run / "test-result.yaml"))["results"]


def tree(path, skip=()):
    return {
        str(p.relative_to(path)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(path.rglob("*"))
        if p.is_file() and p.name not in skip and "__pycache__" not in p.parts
    }


def test_import_and_package_imports_packages_and_tests(work):
    model, config = work.write_model()
    done = work.servemi("import-and-package", "python", model, "--config", config, "--packager", "python")
    assert done.returncode == 0, done.stderr
    assert "servemi_model_shout-1.0.0-py3-none-any.whl: passed" in done.stdout
    (run,) = work.runs()
    (entry,) = results(run)
    wheel = run / "dist" / "servemi_model_shout-1.0.0-py3-none-any.whl"
    assert entry["distributable"] == wheel.name
    assert entry["sha256"] == hashlib.sha256(wheel.read_bytes()).hexdigest()
    assert entry["status"] == "passed" and entry["reason"] is None
    assert entry["examples"] == [{"name": "example-1", "status": "passed"}]
    assert {"python", "platform", "uv"} <= set(entry["environment"])
    assert entry["servemi_version"] and entry["tested_at"].endswith("Z")


def test_the_three_commands_one_after_another_give_the_same_result(work, tmp_path):
    model, config = work.write_model()
    assert (
        work.servemi(
            "import-and-package", "python", model, "--config", config, "--packager", "python"
        ).returncode
        == 0
    )
    (chained,) = work.runs()
    spec_chained = next((work.root / "specs" / "shout").glob("2*")).resolve()
    separate = type(work)(tmp_path / "separate", work.env)
    separate.root.mkdir()
    model2, config2 = separate.write_model()
    assert separate.servemi("import", "python", model2, "--config", config2).returncode == 0
    spec_dir = next((separate.root / "specs" / "shout").glob("2*"))
    assert separate.servemi("package", spec_dir, "--packager", "python").returncode == 0
    (run,) = separate.runs()
    wheel = next((run / "dist").glob("*.whl"))
    assert separate.servemi("package", "test", wheel).returncode == 0

    skip = {"suggested-config.yaml", "spec-provenance.yaml", "package-config-provenance.yaml", "build.json"}
    assert (spec_dir / "spec.yaml").read_text() == (spec_chained / "spec.yaml").read_text()
    assert tree(spec_dir, skip) == tree(spec_chained, skip)
    assert tree(run / "src", skip) == tree(chained / "src", skip)
    assert (run / "package-config.yaml").read_text() == (chained / "package-config.yaml").read_text()
    assert (run / "pylock.toml").read_text() == (chained / "pylock.toml").read_text()
    (a,), (b,) = results(run), results(chained)
    for key in ("distributable", "status", "reason", "examples", "servemi_version", "environment"):
        assert a[key] == b[key], key


def test_a_failing_example_gives_failed_and_exit_3(work):
    model, config = work.write_model(expected="WRONG")
    done = work.servemi("import-and-package", "python", model, "--config", config, "--packager", "python")
    assert done.returncode == 3, done.stderr
    assert "servemi_model_shout-1.0.0-py3-none-any.whl: failed" in done.stdout
    (entry,) = results(work.runs()[0])
    assert entry["status"] == "failed"
    assert entry["examples"] == [{"name": "example-1", "status": "failed"}]
    assert "FAIL example-1" in done.stderr  # the package's own output is shown


def test_a_new_test_replaces_the_entry_for_the_same_file(work):
    model, config = work.write_model()
    work.servemi("import", "python", model, "--config", config)
    spec_dir = next((work.root / "specs" / "shout").glob("2*"))
    assert work.servemi("package", spec_dir, "--packager", "python").returncode == 0
    wheel = next((work.runs()[0] / "dist").glob("*.whl"))
    assert work.servemi("package", "test", wheel).returncode == 0
    assert work.servemi("package", "test", wheel).returncode == 0
    assert len(results(work.runs()[0])) == 1


def test_the_environment_it_tests_in_has_only_the_runtime_and_its_spec_library(work):
    # the package passes `test` in an environment built from the lock and the wheel alone (R-FUNC-PKG-002)
    model, config = work.write_model()
    done = work.servemi("import-and-package", "python", model, "--config", config, "--packager", "python")
    assert done.returncode == 0, done.stderr
    lock = (work.runs()[0] / "pylock.toml").read_text()
    names = set(re.findall(r'name = "(servemi[^"]*)"', lock))
    assert names == {"servemi-inference-runtime", "servemi-spec"}


def test_an_edited_package_config_is_refused_before_anything_is_installed(work):
    model, config = work.write_model()
    work.servemi("import-and-package", "python", model, "--config", config, "--packager", "python")
    run = work.runs()[0]
    path = run / "package-config.yaml"
    path.write_text(path.read_text().replace("1.0.0", "9.9.9", 1))
    wheel = next((run / "dist").glob("*.whl"))
    again = work.servemi("package", "test", wheel)
    assert again.returncode == 2
    assert "changed since it was written" in again.stderr


def test_a_file_outside_a_run_is_refused(work, tmp_path):
    stray = tmp_path / "x.whl"
    stray.write_bytes(b"x")
    done = work.servemi("package", "test", stray)
    assert done.returncode == 2 and "not in the dist/ of a package run" in done.stderr
    assert work.servemi("package", "test", tmp_path / "missing.whl").returncode == 2


def test_a_distributable_that_cannot_be_tested_is_not_tested_and_exits_4(work):
    model, config = work.write_model()
    work.servemi("import", "python", model, "--config", config)
    spec_dir = next((work.root / "specs" / "shout").glob("2*"))
    work.servemi("package", spec_dir, "--packager", "python")
    run = work.runs()[0]
    deb = run / "dist" / "servemi-model-shout_1.0.0_amd64.deb"
    deb.write_bytes(b"not a real deb")
    done = work.servemi("package", "test", deb)
    assert done.returncode == 4
    (entry,) = [r for r in results(run) if r["distributable"] == deb.name]
    assert entry["status"] == "not-tested" and entry["reason"]
