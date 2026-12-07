"""bytes fields: base64 on the wire, ``--input-file`` (R-FUNC-SPEC-018)."""

from __future__ import annotations

import base64
import json

import pytest


def python_field(schema):
    return {"kind": "python", "schema": schema}


STEPS = """\
def load(artifact_paths, inference_args):
    def call(blob):
        return {"size": len(blob), "back": blob[::-1]}

    return call


def preprocess(inputs, parameters):
    return (), {"blob": inputs.blob}


def postprocess(raw):
    return raw
"""

SPEC = {
    "io": {
        "batched": False,
        "casting": "safe",
        "inputs": {"blob": python_field({"type": "string", "contentEncoding": "base64"})},
        "parameters": {},
        "outputs": {
            "size": python_field({"type": "integer"}),
            "back": python_field({"type": "string", "contentEncoding": "base64"}),
        },
    },
    "examples": [
        {
            "name": "bytes",
            "request": {"inputs": {"blob": "AAEC"}, "parameters": {}},
            "response": {"outputs": {"size": 3, "back": "AgEA"}},
            "tolerance": {"atol": 0, "rtol": 0},
        }
    ],
}


@pytest.fixture
def blobs(build):
    return build("rt-bytes", spec=SPEC, steps=STEPS)


def test_base64_in_and_out(blobs):
    run = blobs.cli("predict", stdin=json.dumps({"inputs": {"blob": "AAEC"}}))
    assert run.returncode == 0, run.stderr.decode()
    assert json.loads(run.stdout) == {"outputs": {"size": 3, "back": "AgEA"}}


def test_invalid_base64_names_the_field(blobs):
    for bad in ("AAE", "AA-C", "not base64!"):
        run = blobs.cli("predict", stdin=json.dumps({"inputs": {"blob": bad}}))
        assert run.returncode == 2, bad
        assert json.loads(run.stdout)["error"]["errors"][0]["path"] == "inputs.blob"


def test_input_file_reads_the_bytes_of_a_file(blobs, tmp_path):
    data = bytes(range(256)) * 10
    path = tmp_path / "blob.bin"
    path.write_bytes(data)
    run = blobs.cli("predict", "--input-file", f"blob={path}")
    assert run.returncode == 0, run.stderr.decode()
    out = json.loads(run.stdout)["outputs"]
    assert out["size"] == len(data) and base64.b64decode(out["back"]) == data[::-1]


def test_input_file_errors_exit_2(blobs, tmp_path):
    assert blobs.cli("predict", "--input-file", "nope=x").returncode == 2
    assert blobs.cli("predict", "--input-file", "blob").returncode == 2
    assert blobs.cli("predict", "--input-file", f"blob={tmp_path / 'missing'}").returncode in (2, 4)
    assert blobs.cli("predict", "--batch", "--input-file", "blob=x").returncode == 2


def test_the_example_passes(blobs):
    assert blobs.cli("test").stdout.decode().splitlines() == ["PASS bytes"]
