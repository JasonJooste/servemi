"""``servemi package``: the stages, the run directory and what is rejected (MVP-V-007)."""

from __future__ import annotations

import os

from servemi_spec._runtime.yamlconf import load_yaml_file, to_plain


def package(run, capsys, imported, *args, packager="python"):
    return run(["package", imported, "--packager", packager, *args], capsys)


def test_a_run_holds_the_config_files_lock_source_and_dist(work, imported, fake, run, capsys):
    code, out, err = package(run, capsys, imported)
    assert code == 0, err
    latest = (work / "packages" / "knn-model" / "python" / "latest").resolve()
    assert out.startswith("packaged knn-model (python) into packages/knn-model/python/")
    names = {p.name for p in latest.iterdir()}
    assert names == {
        "package-config.yaml",
        "package-config-provenance.yaml",
        "suggested-package-config.yaml",
        "pylock.toml",
        "src",
        "dist",
    }
    assert (work / "packages" / ".gitignore").read_text() == "*\n"
    assert (latest / "src" / "marker.txt").read_text() == "knn-model 1.0.0\n"


def test_the_sidecar_records_the_spec_name_and_integrity(work, imported, fake, run, capsys):
    assert package(run, capsys, imported)[0] == 0
    latest = (work / "packages" / "knn-model" / "python" / "latest").resolve()
    sidecar = to_plain(load_yaml_file(latest / "package-config-provenance.yaml"))
    spec = to_plain(load_yaml_file(imported / "spec.yaml"))
    assert sidecar["spec"] == {"name": "knn-model", "hash": spec["integrity"]["spec"]}
    assert sidecar["meta"]["packager"]["name"] == "python"
    assert (
        sidecar["meta"]["package_config_hash"]
        == to_plain(load_yaml_file(latest / "package-config.yaml"))["integrity"]["package_config"]
    )


def test_a_spec_yaml_path_names_its_workspace(imported, fake, run, capsys):
    assert package(run, capsys, imported / "spec.yaml")[0] == 0


def test_a_second_run_gets_its_own_directory_and_latest_moves(work, imported, fake, run, capsys):
    for _ in range(2):
        assert package(run, capsys, imported)[0] == 0
    parent = work / "packages" / "knn-model" / "python"
    runs = sorted(p.name for p in parent.iterdir() if p.name != "latest")
    assert len(runs) == 2
    assert os.readlink(parent / "latest") == runs[-1]


def test_the_spec_sidecar_is_copied_verbatim(work, imported, fake, run, capsys):
    assert package(run, capsys, imported)[0] == 0
    latest = (work / "packages" / "knn-model" / "python" / "latest").resolve()
    assert (latest / "src" / "spec-provenance.yaml").read_bytes() == (
        imported / "spec-provenance.yaml"
    ).read_bytes()
    assert fake.packager.calls[0]["sidecars"].package_config.name == "package-config-provenance.yaml"


def test_missing_spec_is_rejected(work, fake, run, capsys):
    code, _, err = run(["package", work / "nowhere", "--packager", "python"], capsys)
    assert code == 2
    assert "nowhere: no such file or directory" in err


def test_a_changed_spec_is_rejected_with_its_checksum(imported, fake, run, capsys):
    spec = imported / "spec.yaml"
    spec.write_text(spec.read_text().replace("version: 1.0.0", "version: 1.0.1", 1))
    code, _, err = package(run, capsys, imported)
    assert code == 2
    assert "integrity.spec" in err
    assert not fake.packager.calls


def test_changed_code_is_rejected_naming_the_file(imported, fake, run, capsys):
    (imported / "code" / "knn" / "model.py").write_text("# edited\n")
    code, _, err = package(run, capsys, imported)
    assert code == 2
    assert "integrity.code: code/knn/model.py changed" in err


def test_an_incomplete_spec_workspace_names_the_suggested_config(work, knn, run, capsys, fake):
    config = knn["config"]
    config.write_text(config.read_text().replace("  license: MIT\n", ""))
    assert run(["import", "python", knn["model"], "--config", config], capsys)[0] == 2
    workspace = (work / "specs" / "knn-model" / "latest").resolve()
    code, _, err = run(["package", workspace, "--packager", "python"], capsys)
    assert code == 2
    assert "spec.yaml: no such file" in err
    assert "suggested-config.yaml" in err


def test_unknown_packager(imported, fake, run, capsys, monkeypatch):
    monkeypatch.undo()
    code, _, err = package(run, capsys, imported, packager="zip")
    assert code == 2
    assert "no packager 'zip'" in err


def test_a_failed_run_is_kept_and_not_successful(work, imported, fake, run, capsys):
    fake.packager.fail_assemble = True
    code, _, err = package(run, capsys, imported)
    assert code == 1
    assert "assemble failed" in err
    latest = (work / "packages" / "knn-model" / "python" / "latest").resolve()
    assert (latest / "pylock.toml").is_file() and (latest / "src").is_dir()
    assert not any((latest / "dist").iterdir())


def test_failed_runs_are_pruned_to_the_setting_and_never_a_successful_one(work, imported, fake, run, capsys):
    assert package(run, capsys, imported)[0] == 0
    parent = work / "packages" / "knn-model" / "python"
    good = (parent / "latest").resolve().name
    fake.packager.fail_assemble = True
    for _ in range(4):
        assert package(run, capsys, imported, "--packaging.keep-failed-runs", "2")[0] == 1
    names = sorted(p.name for p in parent.iterdir() if p.name != "latest")
    assert good in names and len(names) == 3
    assert (parent / "latest").resolve().name == names[-1]


def test_a_development_source_is_warned_about(work, imported, fake, run, capsys):

    from servemi.packaging.pipeline import development_sources
    from servemi_spec import check_workspace

    spec, _ = check_workspace(imported)
    local = [a for a in spec.artifacts.values() if not a.source.startswith(("https://", "bundled"))]
    assert len(development_sources(spec)) == len(local)
    code, _, err = package(run, capsys, imported)
    assert code == 0
    assert ("development source" in err) == bool(local)
