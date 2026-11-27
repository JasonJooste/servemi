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
