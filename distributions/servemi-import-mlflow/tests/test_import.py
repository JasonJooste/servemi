"""``servemi import mlflow`` (R-FUNC-IMP-001, R-FUNC-IMP-002, R-FUNC-IMP-020): the committed reference models,
a fake tracking server for ``runs:/`` and ``models:/``."""

from __future__ import annotations

import hashlib

from servemi_import_mlflow import dependencies
from servemi_spec._runtime.yamlconf import load_yaml_file, to_plain


def latest(work, name):
    return (work / "specs" / name / "latest").resolve()


def spec_of(work, name):
    return to_plain(load_yaml_file(latest(work, name) / "spec.yaml"))


def test_a_model_directory_with_named_tensors_and_a_parameter(work, run, config, reference):
    code, out, err = run("import", "mlflow", reference("ref-mlflow-tensor"), "--config", config(TENSOR))
    assert code == 0, err
    spec = spec_of(work, "scaler")
    assert spec["io"]["batched"] is True
    assert list(spec["io"]["inputs"]) == ["left", "right"]
    assert spec["io"]["parameters"] == {"factor": {"type": "number", "default": 1.0}}
    assert spec["io"]["outputs"] == {"predictions": {"kind": "tensor", "dtype": "float32", "shape": [3]}}
    assert spec["model"] == {
        "code": {"dir": "code", "entry": None, "steps": "_servemi_steps"},
        "inference_args": {},
    }
    assert spec["environment"]["dependencies"] == ["mlflow==3.1.4", "numpy>=1.26", "pandas>=2.1"]
    group = spec["artifacts"]["mlflow_model"]["files"]
    assert sorted(group) == [
        "MLmodel",
        "conda.yaml",
        "python_env.yaml",
        "python_model.pkl",
        "requirements.txt",
    ]
    model = reference("ref-mlflow-tensor")
    entry = group["python_model.pkl"]
    assert entry["source"] == (model / "python_model.pkl").resolve().as_uri()
    assert entry["sha256"] == hashlib.sha256((model / "python_model.pkl").read_bytes()).hexdigest()
    assert entry["size"] == (model / "python_model.pkl").stat().st_size
    assert (latest(work, "scaler") / "code" / "_servemi_steps.py").is_file()


def test_the_steps_module_holds_the_signature_and_the_output_form(work, run, config, reference):
    code, _, err = run(
        "import",
        "mlflow",
        reference("ref-mlflow-tensor"),
        "--config",
        config(TENSOR),
        "--importer.output-form",
        "ndarray",
    )
    assert code == 0, err
    steps = (latest(work, "scaler") / "code" / "_servemi_steps.py").read_text()
    assert steps.startswith("# SPDX-License-Identifier: MIT-0")
    assert "'inputs_form': 'named-tensors'" in steps and "'output_form': 'ndarray'" in steps
    sidecar = to_plain(load_yaml_file(latest(work, "scaler") / "spec-provenance.yaml"))["meta"]
    assert sidecar["importer"]["name"] == "mlflow" and sidecar["importer_settings"] == {
        "output_form": "ndarray"
    }
    assert sidecar["libraries"]["mlflow"] == "3.1.4"
    assert sidecar["resolved_revision"] is None or sidecar["resolved_revision"].startswith("mlflow-run:")


def test_named_columns_are_a_table_and_an_unnamed_column_a_python_list(work, run, config, reference):
    code, _, err = run("import", "mlflow", reference("ref-mlflow-sklearn"), "--config", config(SKLEARN))
    assert code == 0, err
    spec = spec_of(work, "pricer")
    assert spec["io"]["inputs"]["data"]["kind"] == "table"
    assert list(spec["io"]["inputs"]["data"]["columns"]) == ["area", "rooms"]
    assert spec["io"]["outputs"] == {"predictions": {"kind": "python", "schema": {"type": "number"}}}
    assert spec["environment"]["dependencies"] == ["mlflow==3.1.4", "scikit-learn>=1.5", "pandas>=2.1"] or (
        "scikit-learn>=1.5" in spec["environment"]["dependencies"]
    )


def test_the_python_version_is_a_gap_with_a_suggestion(work, run, config, reference):
    text = TENSOR.replace('environment: {python: ">=3.12"}\n', "")
    code, _, err = run("import", "mlflow", reference("ref-mlflow-tensor"), "--config", config(text))
    assert code == 2
    assert "environment.python" in err and "logged with Python 3.12.12" in err
    suggested = (latest(work, "scaler") / "suggested-config.yaml").read_text()
    assert '">=3.12"' in suggested or "'>=3.12'" in suggested or ">=3.12" in suggested


def test_a_run_and_a_registered_model_are_read_from_the_tracking_server(work, run, config, tracking):
    code, _, err = run("import", "mlflow", "runs:/r1/model", "--config", config(TENSOR))
    assert code == 0, err
    spec = spec_of(work, "scaler")
    sources = {n: f["source"] for n, f in spec["artifacts"]["mlflow_model"]["files"].items()}
    assert sources["MLmodel"].startswith("http://127.0.0.1:") and "/get-artifact?" in sources["MLmodel"]
    assert "run_id=r1" in sources["MLmodel"] and "path=model%2FMLmodel" in sources["MLmodel"]
    sidecar = to_plain(load_yaml_file(latest(work, "scaler") / "spec-provenance.yaml"))["meta"]
    assert sidecar["model_ref"] == "runs:/r1/model" and sidecar["resolved_revision"] == "mlflow-run:r1"
    # the same files as a directory: same checksums
    run("import", "mlflow", "models:/scaler/3", "--config", config(TENSOR))
    again = spec_of(work, "scaler")
    assert again["metadata"]["version"] == "1.0.0"  # a level of the user wins over the registry's number
    assert {n: f["sha256"] for n, f in again["artifacts"]["mlflow_model"]["files"].items()} == {
        n: f["sha256"] for n, f in spec["artifacts"]["mlflow_model"]["files"].items()
    }


def test_the_downloads_are_in_the_artifact_cache_by_hash(work, run, config, tracking):
    import os
    from pathlib import Path

    run("import", "mlflow", "runs:/r1/model", "--config", config(TENSOR))
    spec = spec_of(work, "scaler")
    cache = (
        Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "servemi" / "artifacts" / "sha256"
    )
    for entry in spec["artifacts"]["mlflow_model"]["files"].values():
        assert hashlib.sha256((cache / entry["sha256"]).read_bytes()).hexdigest() == entry["sha256"]


def test_a_registered_model_version_is_extracted_when_no_level_sets_it(work, run, config, tracking):
    text = TENSOR.replace("version: 1.0.0, ", "")
    code, _, err = run("import", "mlflow", "models:/scaler/3", "--config", config(text))
    assert code == 0, err
    assert spec_of(work, "scaler")["metadata"]["version"] == "3"


def test_references_that_cannot_be_read_say_why(work, run, config, reference, monkeypatch, tmp_path):
    cfg = config(TENSOR)
    empty = tmp_path / "empty"
    empty.mkdir()
    assert "no MLmodel" in run("import", "mlflow", empty, "--config", cfg)[2]
    assert "not a directory" in run("import", "mlflow", tmp_path / "nowhere", "--config", cfg)[2]
    assert "set MLFLOW_TRACKING_URI" in run("import", "mlflow", "runs:/r1/model", "--config", cfg)[2]
    assert "runs:/<run_id>/<artifact path>" in run("import", "mlflow", "runs:/r1", "--config", cfg)[2]
    assert "only directories" in run("import", "mlflow", "s3://bucket/model", "--config", cfg)[2]
    assert "a version number" in run("import", "mlflow", "models:/scaler/latest", "--config", cfg)[2]


def test_a_run_without_that_model_is_refused(work, run, config, tracking):
    code, _, err = run("import", "mlflow", "runs:/r1/other", "--config", config(TENSOR))
    assert code == 2 and "no MLmodel under other" in err


def test_an_unreachable_tracking_server_is_an_environment_failure(work, run, config, monkeypatch):
    monkeypatch.setenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:9")
    code, _, err = run("import", "mlflow", "runs:/r1/model", "--config", config(TENSOR))
    assert code == 4 and "127.0.0.1:9" in err


def test_another_importers_setting_is_refused(work, run, config, reference):
    code, _, err = run(
        "import",
        "mlflow",
        reference("ref-mlflow-tensor"),
        "--config",
        config(TENSOR),
        "--importer.entry",
        "a:B",
    )
    assert code != 0 and "entry" in err


def test_the_requirements_lose_their_local_versions():
    text = "# a comment\ntorch==2.4.0+cpu\nnumpy>=1.26  # pinned\n-r other.txt\n\nscikit-learn==1.5.2+cu121\nnot a requirement !!\n"
    assert dependencies(text) == ["torch==2.4.0", "numpy>=1.26", "scikit-learn==1.5.2"]


TENSOR = """
metadata: {name: scaler, version: 1.0.0, description: Adds., authors: [{name: Ada}], license: MIT, source: "https://example.org/s"}
environment: {python: ">=3.12"}
examples:
  - request:
      inputs:
        left: {dtype: float32, shape: [3], data: [1, 2, 3]}
        right: {dtype: float32, shape: [3], data: [4, 5, 6]}
      parameters: {factor: 2.0}
    response:
      outputs:
        predictions: {dtype: float32, shape: [3], data: [10, 14, 18]}
"""

SKLEARN = """
metadata: {name: pricer, version: 1.0.0, description: Prices., authors: [{name: Ada}], license: MIT, source: "https://example.org/p"}
environment: {python: ">=3.12"}
examples:
  - request: {inputs: {data: {area: 100.0, rooms: 3}}, parameters: {}}
    response: {outputs: {predictions: 200.0}}
    tolerance: {atol: 0.001, rtol: 0.001}
"""
