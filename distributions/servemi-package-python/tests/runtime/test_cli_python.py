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
    assert lines[0] == "servemi-model-rt-echo 1.0.0"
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


def test_help_hides_the_advanced_flag_but_accepts_it(echo):
    run = echo.cli("--help")
    assert "--env.reject-unknown" not in run.stdout.decode()
    assert "--log.level" in run.stdout.decode()
    assert echo.cli("--env.reject-unknown", "false", "--version").returncode == 0


def test_config_flags_go_before_or_after_the_command_once(echo):
    import json

    request = '{"inputs": {"text": "ab"}}'
    assert echo.cli("--log.level", "nope", "predict", stdin=request).returncode != 0  # read before
    assert echo.cli("predict", "--log.level", "nope", stdin=request).returncode != 0  # read after
    assert echo.cli("predict", "--log.level", "debug", stdin=request).returncode == 0
    for twice in (
        ("--log.level", "info", "predict", "--log.level", "debug"),
        ("--log.level", "info", "--log.level", "debug", "predict"),
    ):
        run = echo.cli(*twice, stdin=request)
        assert run.returncode == 2
        assert "--log.level is given 2 times" in json.loads(run.stdout)["error"]["message"]


def test_config_files_before_and_after_the_command_are_all_read_in_order(echo, tmp_path):
    request = '{"inputs": {"text": "ab"}}'
    first, second = tmp_path / "a.yaml", tmp_path / "b.yaml"
    first.write_text("log: {level: nope}\n")  # invalid alone
    second.write_text("log: {format: json}\n")
    assert echo.cli("--config", str(first), "predict", "--config", str(second), stdin=request).returncode != 0
    second.write_text("log: {level: debug}\n")
    run = echo.cli("--config", str(first), "predict", "--config", str(second), stdin=request)
    assert run.returncode == 0, run.stderr  # the later file wins over the earlier one


def test_a_usage_error_of_predict_still_writes_the_error_document(echo):
    import json

    for args in (("predict", "--nope"), ("predict", "--log_level", "debug")):
        run = echo.cli(*args, stdin='{"inputs": {"text": "ab"}}')
        assert run.returncode == 2
        assert json.loads(run.stdout)["error"]["code"] == "invalid_input"


def test_unknown_option_exits_2(echo):
    assert echo.cli("predict", "--nope").returncode == 2
    assert echo.cli().returncode == 2


def test_an_unexpected_failure_exits_1(echo):
    import subprocess
    import sys

    code = (
        f"import sys; from {echo.module} import cli\n"
        "def boom(args): raise KeyError('oops')\n"
        "cli.run = boom\n"
        "sys.exit(cli.main(['predict']))\n"
    )
    run = subprocess.run([sys.executable, "-c", code], env=echo.env, capture_output=True, input=b"{}")
    assert run.returncode == 1
    assert json.loads(run.stdout)["error"]["code"] == "internal_error"


def test_the_package_imports_no_servemi_code_but_the_runtime_and_the_spec_library(echo):
    import subprocess
    import sys

    code = (
        "import sys, runpy\n"
        "class Block:\n"
        "    def find_spec(self, name, path=None, target=None):\n"
        "        if name.split('.')[0].startswith('servemi') and not name.startswith('servemi_model_') and name.split('.')[0] not in "
        "('servemi_inference_runtime', 'servemi_spec'):\n"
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
    from servemi_inference_runtime import install_check as module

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
            "casting": "safe",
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
        "predict",
        "--batch",
        stdin='{"inputs": {"x": {"type": "numpy", "dtype": "float32", "shape": [0, 1, 2], "value": []}}}',
    )
    assert run.returncode == 2


def test_python_kind_values_are_strict_in_python_and_in_json(echo):
    import json

    import pytest
    from pydantic import ValidationError

    module = echo.load()
    with pytest.raises(ValidationError):
        module.Params(times="3")  # no conversion from text (MVP-D-057)
    assert module.Params(times=3).times == 3
    run = echo.cli("predict", stdin='{"inputs": {"text": "ab"}, "parameters": {"times": "3"}}')
    assert run.returncode == 2 and json.loads(run.stdout)["error"]["code"] == "invalid_input"


def test_fetch_and_the_constructor_warn_about_a_cuda_torch(echo, tmp_path):
    """R-FUNC-INF-013: a CUDA build installed (a dist-info is enough for ``importlib.metadata``)."""
    import subprocess
    import sys

    fake = tmp_path / "fake-site"
    info = fake / "torch-2.4.0+cu121.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: torch\nVersion: 2.4.0+cu121\n", encoding="utf-8"
    )
    env = {**echo.env, "PYTHONPATH": f"{fake}:{echo.env.get('PYTHONPATH', '')}"}

    fetched = echo.cli("fetch", env=env)
    assert fetched.returncode == 0, fetched.stderr.decode()
    made = subprocess.run(
        [sys.executable, "-c", f"import {echo.module} as m; m.Model()"],
        env=env,
        capture_output=True,
        check=False,
    )
    assert made.returncode == 0, made.stderr.decode()
    for stderr in (fetched.stderr.decode(), made.stderr.decode()):
        assert (
            stderr.count("runs on the CPU only") == 1
            and "torch (cu121)" in stderr
            and "--index-url" in stderr
        )
