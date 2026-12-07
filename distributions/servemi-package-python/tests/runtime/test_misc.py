"""Smaller acceptance criteria of the runtime: the CLI's thinness, mismatch output, sidecars."""

from __future__ import annotations

import json
import subprocess
import sys


def test_an_invalid_request_never_reaches_the_model(echo):
    run = echo.cli("predict", stdin='{"inputs": {"text": 5}}')
    assert run.returncode == 2
    assert b"hello from predict" not in run.stderr  # the model prints when it is called


def test_the_cli_calls_the_models_predict(echo):
    code = (
        "import sys\n"
        f"from {echo.module} import Model, cli\n"
        "calls = []\n"
        "def fake(self, inputs, parameters=None):\n"
        "    calls.append(inputs)\n"
        "    raise SystemExit(0 if calls else 1)\n"
        "Model.predict = fake\n"
        "try:\n"
        "    cli.main(['predict'])\n"
        "except SystemExit as e:\n"
        "    sys.exit(e.code)\n"
        "sys.exit(7)\n"
    )
    run = subprocess.run(
        [sys.executable, "-c", code], env=echo.env, input=b'{"inputs": {"text": "a"}}', capture_output=True
    )
    assert run.returncode in (0, 3), run.stderr.decode()  # reached the patched predict


def test_a_mismatch_prints_expected_actual_and_a_suggested_snippet(build):
    from copy import deepcopy

    steps = (
        "def load(a, b):\n    return lambda text, times: {'echo': text, 'length': 99}\n"
        "def preprocess(i, p):\n    return (), {'text': i.text, 'times': p.times}\n"
        "def postprocess(r):\n    return r\n"
    )
    spec = {
        "io": {
            "batched": False,
            "casting": "safe",
            "inputs": {"text": {"kind": "python", "schema": {"type": "string"}}},
            "parameters": {"times": {"type": "integer", "default": 1}},
            "outputs": {
                "echo": {"kind": "python", "schema": {"type": "string"}},
                "length": {"kind": "python", "schema": {"type": "integer"}},
            },
        },
        "examples": [
            {
                "name": "wrong",
                "request": {"inputs": {"text": "ab"}, "parameters": {}},
                "response": {"outputs": {"echo": "ab", "length": 2}},
                "tolerance": {"atol": 0, "rtol": 0},
            }
        ],
    }
    built = build("rt-mismatch", spec=deepcopy(spec), steps=steps)
    run = built.cli("test")
    assert run.returncode == 3
    out = run.stdout.decode()
    assert out.splitlines()[0].startswith("FAIL wrong")
    assert "expected 2" in out and "99" in out and "# suggested" in out


def test_the_package_carries_its_sidecars_and_version_reports_the_hashes(echo):
    names = {p.name for p in (echo.package_dir / "_servemi").iterdir()}
    assert {"spec.yaml", "package-config.yaml", "build.json", "spec-provenance.yaml"} <= names
    lines = echo.cli("--version").stdout.decode().splitlines()
    assert "spec sha256:" in lines[3] and "lock sha256:" in lines[3]


def test_the_codec_setting_accepts_json_only_and_frames_say_so(echo, session):
    assert echo.cli("--codec", "json", "predict", stdin='{"inputs": {"text": "a"}}').returncode == 0
    assert echo.cli("--codec", "msgpack", "predict", stdin="{}").returncode == 4
    s = session(echo)
    s.recv()
    s.send("predict", '{"inputs": {"text": "a"}}')
    assert s.recv()[0] == "result"  # recv asserts the media type is application/json
    s.close()


def test_an_unreadable_example_file_fails_that_example_only(tensor):
    base = tensor.package_dir / "_examples"
    base.mkdir(exist_ok=True)
    (base / "bad.json").write_text("{not json")
    examples = json.loads((base / "examples.json").read_text())
    broken = json.loads(json.dumps(examples[0]))
    broken["name"] = "broken-file"
    broken["request"]["inputs"]["x"] = {"file": "bad.json"}
    (base / "examples.json").write_text(json.dumps([broken, *examples]))
    run = tensor.cli("test")
    lines = run.stdout.decode().splitlines()
    assert run.returncode == 3, run.stderr.decode()
    assert lines[0].startswith("FAIL broken-file") and "PASS points" in lines


PICKLE_STEPS = """\
import pickle


def load(artifact_paths, inference_args):
    with open(artifact_paths.model, "rb") as handle:
        scaler = pickle.load(handle)
    return scaler.apply


def preprocess(inputs, parameters):
    return (inputs.x,), {}


def postprocess(raw):
    return {"y": raw}
"""

SCALER = """\
class Scaler:
    def __init__(self, factor):
        self.factor = factor

    def apply(self, x):
        return x * self.factor
"""


def test_a_pickle_naming_a_user_class_by_its_original_module_loads(build, tmp_path):
    """MVP-OPEN-004: the copy of the user's code is also known by the original names while ``load`` runs."""
    import pickle
    import types

    original = types.ModuleType("knn.features")
    exec(SCALER, original.__dict__)  # noqa: S102 - the class is defined as the user's module would
    sys.modules["knn"], sys.modules["knn.features"] = types.ModuleType("knn"), original
    try:
        blob = pickle.dumps(original.Scaler(3))
    finally:
        del sys.modules["knn"], sys.modules["knn.features"]
    assert b"knn.features" in blob
    built = build(
        "rt-pickle",
        spec={
            "io": {
                "batched": False,
                "casting": "safe",
                "inputs": {"x": {"kind": "python", "schema": {"type": "integer"}}},
                "parameters": {},
                "outputs": {"y": {"kind": "python", "schema": {"type": "integer"}}},
            },
            "examples": [
                {
                    "name": "triple",
                    "request": {"inputs": {"x": 2}, "parameters": {}},
                    "response": {"outputs": {"y": 6}},
                    "tolerance": {"atol": 0, "rtol": 0},
                }
            ],
        },
        steps=PICKLE_STEPS,
        code={"knn/__init__.py": "", "knn/features.py": SCALER},
        bundled={"model": blob},
    )
    run = built.cli("predict", stdin='{"inputs": {"x": 5}, "parameters": {}}')
    assert run.returncode == 0, run.stderr.decode()
    assert json.loads(run.stdout) == {"outputs": {"y": 15}}
    assert "knn" not in sys.modules and "knn.features" not in sys.modules
