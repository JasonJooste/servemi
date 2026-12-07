"""The MLflow reference models through import, package and test (R-FUNC-IMP-020): they need ``uv``, the package
index (MLflow and scikit-learn are installed into the package's own environment) and about a minute each.

The models' ``requirements.txt`` ask for the full ``mlflow`` package; the tests swap in ``mlflow-skinny``, which is
what a porter serving a model would do to keep the package small.
"""

from __future__ import annotations

from pathlib import Path

from servemi_spec.yamlconf import load_yaml_file, to_plain

REFERENCE = Path(__file__).parents[1] / "reference" / "mlflow"

TENSOR = """
metadata: {name: scaler, version: 1.0.0, description: Adds., authors: [{name: Ada}], license: MIT, source: "https://example.org/s"}
environment: {python: ">=3.12,<3.13"}
examples:
  - request:
      inputs:
        left: {type: numpy, dtype: float32, shape: [3], value: [1, 2, 3]}
        right: {type: numpy, dtype: float32, shape: [3], value: [4, 5, 6]}
      parameters: {factor: 2.0}
    response:
      outputs:
        predictions: {type: numpy, dtype: float32, shape: [3], value: [10, 14, 18]}
"""

SKLEARN = """
metadata: {name: pricer, version: 1.0.0, description: Prices., authors: [{name: Ada}], license: MIT, source: "https://example.org/p"}
environment: {python: ">=3.12,<3.13"}
examples:
  - request: {inputs: {data: {area: 100.0, rooms: 3}}, parameters: {}}
    response: {outputs: {predictions: 200.0}}
    tolerance: {atol: 0.001, rtol: 0.001}
"""

SKINNY = "[mlflow-skinny==3.1.4, numpy>=1.26, pandas>=2.1, cloudpickle==3.1.3{extra}]"


def import_and_package(work, model, config_text, extra, *flags):
    config = work.root / "config.yaml"
    config.write_text(config_text, encoding="utf-8")
    return work.servemi(
        "import-and-package", "mlflow", "python", REFERENCE / model, "--config", config,
        "--environment.dependencies", SKINNY.format(extra=extra), *flags,
    )  # fmt: skip


def result_of(work, name):
    (run,) = sorted((work.root / "packages" / name / "python").glob("2*"))
    return to_plain(load_yaml_file(run / "test-result.yaml"))["results"]


def test_named_tensors_a_parameter_and_a_bare_tensor_output_pass_their_example(work):
    done = import_and_package(work, "ref-mlflow-tensor", TENSOR, "")
    assert done.returncode == 0, done.stdout + done.stderr
    (entry,) = result_of(work, "scaler")
    assert entry["status"] == "passed" and entry["examples"] == [{"name": "example-1", "status": "passed"}]


def test_a_table_in_and_a_python_list_out_pass_their_example(work):
    done = import_and_package(work, "ref-mlflow-sklearn", SKLEARN, ", scikit-learn==1.7.0")
    assert done.returncode == 0, done.stdout + done.stderr
    (entry,) = result_of(work, "pricer")
    assert entry["status"] == "passed"


def test_a_wrong_pinned_output_form_fails_the_example_naming_both_forms(work):
    done = import_and_package(work, "ref-mlflow-tensor", TENSOR, "", "--importer.output-form", "dataframe")
    assert done.returncode == 3
    assert "MLflow model returned ndarray, expected dataframe (output_form)" in done.stderr


def test_the_archive_refuses_the_package_because_its_sources_are_local_files(work):
    import sys

    done = import_and_package(work, "ref-mlflow-tensor", TENSOR, "")
    assert done.returncode == 0, done.stderr
    (run,) = sorted((work.root / "packages" / "scaler" / "python").glob("2*"))
    wheel = next((run / "dist").glob("*.whl"))
    import subprocess

    published = subprocess.run(
        [sys.executable, "-m", "servemi_archive", "publish", str(wheel)],
        cwd=work.root, env=work.env, capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert published.returncode == 2 and "development sources" in published.stderr


SKLEARN_FILE = """
metadata: {name: pricer, version: 1.0.0, description: Prices., authors: [{name: Ada}], license: MIT, source: "https://example.org/p"}
environment: {python: ">=3.12,<3.13"}
examples:
  - request: {inputs: {data: {file: house.csv}}, parameters: {}}
    response: {outputs: {predictions: 200.0}}
    tolerance: {atol: 0.001, rtol: 0.001}
"""


def test_a_batched_models_table_example_file_is_its_one_row(work):
    """R-FUNC-SPEC-012, MVP-D-069: found by the MVP's success test, where a one-row CSV failed."""
    (work.root / "house.csv").write_text("area,rooms\n100.0,3\n", encoding="utf-8")
    done = import_and_package(work, "ref-mlflow-sklearn", SKLEARN_FILE, ", scikit-learn==1.7.0")
    assert done.returncode == 0, done.stdout + done.stderr
    (entry,) = result_of(work, "pricer")
    assert entry["status"] == "passed"
