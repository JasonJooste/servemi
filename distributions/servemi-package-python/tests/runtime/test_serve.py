"""The serve session (MVP-V-010): frames, ordering, errors, stdout and parent handling."""

from __future__ import annotations

import json
import os
import signal
import statistics
import subprocess
import sys
import threading
import time


def request(text, times=1):
    return json.dumps({"inputs": {"text": text}, "parameters": {"times": times}})


def test_ready_then_answers_in_order_and_exits_0_when_stdin_closes(echo, session):
    s = session(echo)
    kind, body = s.recv()
    metadata = body.pop("metadata")
    assert kind == "ready" and body == {
        "wire_format": "1",
        "package": "servemi-model-rt-echo",
        "version": "1.0.0",
    }
    assert (
        metadata["package"] == "servemi-model-rt-echo"
        and metadata["version"] == "1.0.0"
        and "spec_sha256" in metadata
    )
    for i in range(1000):
        if i % 2:
            s.send("predict", request(f"m{i}", 2))
            assert s.recv() == ("result", {"outputs": {"echo": f"m{i}" * 2, "length": len(f"m{i}")}})
        else:
            s.send("predict_batch", json.dumps({"inputs": {"text": [f"a{i}", "b"]}, "parameters": {}}))
            assert s.recv() == ("result", {"outputs": {"echo": [f"a{i}", "b"], "length": [len(f"a{i}"), 1]}})
    started = time.monotonic()
    assert s.close() == 0
    assert time.monotonic() - started < 1


def test_pipelined_requests_are_answered_in_order(echo, session):
    s = session(echo)
    s.recv()
    for i in range(50):
        s.send("predict", request(f"p{i}"))
    for i in range(50):
        assert s.recv()[1]["outputs"]["echo"] == f"p{i}"
    assert s.close() == 0


def test_a_model_that_prints_does_not_corrupt_the_stream(echo, session):
    s = session(echo)
    assert s.recv()[0] == "ready"
    s.send("predict", request("x"))
    assert s.recv()[0] == "result"
    s.process.stdin.close()
    assert s.process.wait(timeout=10) == 0
    stderr = s.process.stderr.read()
    assert b"hello from load on stdout" in stderr and b"hello from predict on stdout" in stderr
    assert s.process.stdout.read() == b""  # nothing but frames was ever written


def test_errors_are_frames_and_the_session_goes_on(echo, session):
    s = session(echo)
    s.recv()
    s.send("predict", '{"inputs": {"text": 1}}')
    kind, body = s.recv()
    assert kind == "error" and body["error"]["code"] == "invalid_input"
    assert body["error"]["errors"][0]["path"] == "inputs.text"
    s.send("predict", request("boom"))
    kind, body = s.recv()
    assert kind == "error" and body["error"]["code"] == "model_error"
    s.send("predict", request("fine"))
    assert s.recv()[0] == "result"
    assert s.close() == 0


def test_a_malformed_header_is_answered_with_an_error_and_exit_2(echo, session):
    s = session(echo)
    s.recv()
    s.process.stdin.write(b"predict text/plain 3\nabc")
    s.process.stdin.flush()
    kind, body = s.recv()
    assert kind == "error" and body["error"]["code"] == "invalid_input"
    assert s.process.wait(timeout=10) == 2


def test_an_unknown_frame_type_ends_the_session_with_2(echo, session):
    s = session(echo)
    s.recv()
    s.send("shutdown", "{}")
    assert s.recv()[0] == "error"
    assert s.process.wait(timeout=10) == 2


def test_a_load_error_is_an_error_frame_and_the_exit_code_of_the_failure(artifacts, session):
    s = session(artifacts)
    kind, body = s.recv()
    assert kind == "error" and body["error"]["code"] == "environment_error"
    assert s.process.wait(timeout=10) == 4


def test_four_sessions_run_concurrently_and_each_returns_its_own_results(echo, tensor, session):
    sessions = [
        session(echo),
        session(echo, env={"RT_ECHO__LOG__LEVEL": "debug"}),
        session(tensor),
        session(tensor),
    ]
    results: dict[int, object] = {}

    def work(index, s):
        s.recv()
        for round_ in range(20):
            if s is sessions[0] or s is sessions[1]:
                s.send("predict", request(f"s{index}-{round_}"))
                results[index, round_] = s.recv()[1]["outputs"]["echo"]
            else:
                body = {
                    "inputs": {
                        "x": {
                            "type": "numpy",
                            "dtype": "float32",
                            "shape": [1, 2],
                            "value": [[index, round_]],
                        },
                        "bias": {"type": "numpy", "dtype": "float32", "shape": [2], "value": [0, 0]},
                    },
                    "parameters": {"factor": 1},
                }
                s.send("predict", json.dumps(body))
                results[index, round_] = s.recv()[1]["outputs"]["y"]["value"][0]

    threads = [threading.Thread(target=work, args=(i, s)) for i, s in enumerate(sessions)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    for index in range(4):
        for round_ in range(20):
            expected = f"s{index}-{round_}" if index < 2 else [float(index), float(round_)]
            assert results[index, round_] == expected
    for s in sessions:
        assert s.close() == 0


def test_the_session_ends_when_its_parent_is_killed(echo, tmp_path):
    script = tmp_path / "parent.py"
    script.write_text(
        "import subprocess, sys, time\n"
        f"p = subprocess.Popen([sys.executable, '-m', {echo.module!r}, 'serve', '--stdio'],"
        " stdin=subprocess.PIPE, stdout=subprocess.PIPE)\n"
        "p.stdout.readline()\n"
        "print(p.pid, flush=True)\n"
        "time.sleep(60)\n"
    )
    parent = subprocess.Popen([sys.executable, str(script)], stdout=subprocess.PIPE, env=echo.env)
    child = int(parent.stdout.readline())
    os.kill(parent.pid, signal.SIGKILL)
    parent.wait()
    for _ in range(50):
        try:
            os.kill(child, 0)
        except ProcessLookupError:
            break
        time.sleep(0.1)
    else:
        os.kill(child, signal.SIGKILL)
        raise AssertionError("the session outlived its parent")


def test_a_model_that_logs_a_lot_to_stderr_does_not_block(build, session):
    steps = (
        "import sys\n"
        "def load(a, b):\n"
        "    def call(text):\n"
        "        sys.stderr.write('x' * 1_000_000 + '\\n' * 1)\n"
        "        return text\n"
        "    return call\n"
        "def preprocess(inputs, parameters):\n    return (), {'text': inputs.text}\n"
        "def postprocess(raw):\n    return {'echo': raw}\n"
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
    # the client doesn't read stderr; the package must not block on a full pipe only if it is drained,
    # so the test drains it on a thread, as the REST client does
    built = build("rt-noisy", spec=spec, steps=steps)
    s = session(built)
    threading.Thread(target=lambda: s.process.stderr.read(), daemon=True).start()
    s.recv()
    for _ in range(12):  # 12 MB on stderr
        s.send("predict", json.dumps({"inputs": {"text": "t"}}))
        assert s.recv()[0] == "result"
    assert s.close() == 0


def test_the_added_latency_of_a_session_request_is_small(echo, session):
    module = echo.load()
    model = module.Model()
    inputs = module.Inputs(text="x")
    for _ in range(20):
        model.predict(inputs)
    direct = []
    for _ in range(500):
        started = time.perf_counter()
        model.predict(inputs)
        direct.append(time.perf_counter() - started)
    s = session(echo)
    s.recv()
    body = request("x")
    for _ in range(20):
        s.send("predict", body)
        s.recv()
    via = []
    for _ in range(500):
        started = time.perf_counter()
        s.send("predict", body)
        s.recv()
        via.append(time.perf_counter() - started)
    assert statistics.median(via) - statistics.median(direct) <= 0.05
    s.close()
