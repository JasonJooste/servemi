"""``<pkg> predict``, ``test``, ``--version`` and the exit codes of a python-kind model (R-INT-020, R-INT-021)."""

from __future__ import annotations

import json


def test_predict_writes_exactly_one_json_document(echo):
    run = echo.cli("predict", stdin='{"inputs": {"text": "ab"}, "parameters": {"times": 3}}')
    assert run.returncode == 0, run.stderr.decode()
    assert json.loads(run.stdout) == {"outputs": {"echo": "ababab", "length": 2}}
    assert run.stdout.count(b"\n") == 1
    assert b"hello from predict" in run.stderr  # the model's print went to stderr


def test_parameters_may_be_left_out_when_all_have_defaults(echo):
    run = echo.cli("predict", stdin='{"inputs": {"text": "ab"}}')
    assert json.loads(run.stdout)["outputs"]["echo"] == "ab"


def test_an_invalid_request_exits_2_and_names_the_field(echo):
    run = echo.cli("predict", stdin='{"inputs": {"text": 5}, "parameters": {"times": 0}}')
    assert run.returncode == 2
    document = json.loads(run.stdout)["error"]
    assert document["code"] == "invalid_input"
    assert {"path": "inputs.text", "message": "Input should be a valid string"} in document["errors"]
    assert any(e["path"] == "parameters.times" for e in document["errors"])
    assert b"error:" in run.stderr


def test_a_model_exception_exits_3(echo):
    run = echo.cli("predict", stdin='{"inputs": {"text": "boom"}}')
    assert run.returncode == 3
    assert json.loads(run.stdout)["error"]["code"] == "model_error"
    assert "the model blew up" in json.loads(run.stdout)["error"]["message"]


def test_test_prints_one_line_per_example(echo):
    run = echo.cli("test")
    assert run.returncode == 0, run.stderr.decode()
    assert run.stdout.decode().splitlines() == ["PASS twice", "PASS once"]


def test_version(echo):
    run = echo.cli("--version")
    lines = run.stdout.decode().splitlines()
    assert lines[0] == "rt-echo 1.0.0"
    assert lines[1] == "model: rt-echo 1.0.0 (servemi_spec 0)"
    assert lines[2] == "servemi 0.1.0; importer python 0.1.0; model revision unknown"
    assert lines[3].startswith("spec sha256:") and "lock sha256:" in lines[3]


def test_help_lists_the_exit_codes(echo):
    run = echo.cli("--help")
    assert run.returncode == 0
    for text in (
        "3 model error",
        "4 environment or setup error",
        "predict",
        "serve --stdio",
        "fetch",
        "test",
    ):
        assert text in run.stdout.decode()


def test_unknown_option_exits_2(echo):
    assert echo.cli("predict", "--nope").returncode == 2
    assert echo.cli().returncode == 2


def test_an_unexpected_failure_exits_1(echo):
    import subprocess
    import sys

    code = (
        f"import sys; from {echo.module} import _cli\n"
        "def boom(args): raise KeyError('oops')\n"
        "_cli._run = boom\n"
        "sys.exit(_cli.main(['predict']))\n"
    )
    run = subprocess.run([sys.executable, "-c", code], env=echo.env, capture_output=True, input=b"{}")
    assert run.returncode == 1
    assert json.loads(run.stdout)["error"]["code"] == "internal_error"


def test_the_runtime_imports_no_servemi_distribution(echo):
    import subprocess
    import sys

    code = (
        "import sys, runpy\n"
        "class Block:\n"
        "    def find_spec(self, name, path=None, target=None):\n"
        "        if name.split('.')[0].startswith('servemi'):\n"
        "            raise ImportError('blocked ' + name)\n"
        "sys.meta_path.insert(0, Block())\n"
        f"sys.argv = ['{echo.module}', 'predict']\n"
        f"runpy.run_module('{echo.module}', run_name='__main__')\n"
    )
    run = subprocess.run(
        [sys.executable, "-c", code], env=echo.env, capture_output=True, input=b'{"inputs": {"text": "a"}}'
    )
    assert run.returncode == 0, run.stderr.decode()
    assert json.loads(run.stdout)["outputs"]["echo"] == "a"


def test_the_generated_example_tests_run_with_pytest(echo):
    import subprocess
    import sys

    run = subprocess.run(
        [sys.executable, "-m", "pytest", "--pyargs", f"{echo.module}.tests", "-q", "-p", "no:cacheprovider"],
        env=echo.env,
        capture_output=True,
    )
    assert run.returncode == 0, run.stdout.decode() + run.stderr.decode()
    assert b"2 passed" in run.stdout


def test_accelerator_builds_warn_with_the_cpu_index_command():
    import importlib.util
    import sys
    from pathlib import Path

    import servemi_package_python

    path = Path(servemi_package_python.__file__).parent / "_runtime" / "_install_check.py"
    spec = importlib.util.spec_from_file_location("install_check", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["install_check"] = module
    spec.loader.exec_module(module)
    assert module.accelerator_warnings("p", {"torch": "2.4.0+cpu"}) == []
    assert module.accelerator_warnings("p", {"torch": "2.4.0"}) == []
    (warning,) = module.accelerator_warnings("p", {"torch": "2.4.0+cu121", "torchvision": "0.19.0+cu121"})
    assert "p runs on the CPU only" in warning and "torch (cu121)" in warning and "--index-url" in warning


def test_a_missing_dependency_exits_4_naming_it(build):
    steps = (
        "import not_installed_anywhere\n"
        "def load(a, b):\n    return None\n"
        "def preprocess(i, p):\n    return (), {}\n"
        "def postprocess(r):\n    return {}\n"
    )
    spec = {
        "io": {
            "batched": False,
            "inputs": {"text": {"kind": "python", "schema": {"type": "string"}}},
            "parameters": {},
            "outputs": {"echo": {"kind": "python", "schema": {"type": "string"}}},
        },
        "examples": [
            {
                "name": "one",
                "request": {"inputs": {"text": "t"}, "parameters": {}},
                "response": None,
                "tolerance": {"atol": 0, "rtol": 0},
            }
        ],
    }
    built = build("rt-nodep", spec=spec, steps=steps)
    run = built.cli("predict", stdin='{"inputs": {"text": "t"}}')
    assert run.returncode == 4
    assert "not_installed_anywhere" in json.loads(run.stdout)["error"]["message"]


def test_an_empty_batch_is_refused_for_every_kind(echo, tensor):
    run = echo.cli("predict", "--batch", stdin='{"inputs": {"text": []}}')
    assert run.returncode == 2
    assert "at least 1" in json.loads(run.stdout)["error"]["message"]
    run = tensor.cli(
        "predict", "--batch", stdin='{"inputs": {"x": {"dtype": "float32", "shape": [0, 1, 2], "data": []}}}'
    )
    assert run.returncode == 2
