"""R-POC-001: drive a serve session of a package installed in another environment.

Usage: demo.py <model command…>   e.g.  demo.py /path/to/model-venv/bin/poc-echo serve --stdio
"""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from serve_client import SessionClient, SessionExited

REQUESTS = 1000


def main(command: list[str]) -> None:
    client = SessionClient(command)
    assert client.ready == {"wire_format": "1", "package": "poc-echo", "version": "0.0.0"}, client.ready

    for i in range(REQUESTS):
        if i % 3 == 0:  # a mix of single and batch requests, answered in order
            texts = [f"batch-{i}-{j}" for j in range(i % 5 + 1)]
            reply = client.call("predict_batch", {"inputs": {"text": texts}})
            assert reply["outputs"]["echo"] == texts, (i, reply)
        else:
            reply = client.call("predict", {"inputs": {"text": f"single-{i}"}})
            assert reply["outputs"]["echo"] == f"single-{i}", (i, reply)
    print(f"{REQUESTS} requests answered in order")

    # The model printed to stdout on every request; the frames survived, and it all went to stderr.
    started = time.monotonic()
    code = client.close()
    elapsed = time.monotonic() - started
    assert code == 0, f"exit code {code}"
    assert elapsed < 1.0, f"took {elapsed:.2f} s to exit after stdin closed"
    assert any(b"model says hello on stdout" in line for line in client.stderr_lines)
    print(f"stdin closed: exit code 0 after {elapsed * 1000:.0f} ms")

    # A killed session gives the client "serve session exited (code n)".
    victim = SessionClient(command)
    os.kill(victim.process.pid, signal.SIGKILL)
    try:
        victim.call("predict", {"inputs": {"text": "x"}})
    except SessionExited as exc:
        assert exc.returncode == -signal.SIGKILL, exc.returncode
        print(f"killed session: {exc}")
    else:
        raise AssertionError("a killed session answered")

    # The session exits when its parent is killed (PR_SET_PDEATHSIG, R-REL-004).
    parent = subprocess.Popen(
        [
            sys.executable,
            "-c",
            "import sys, time; from serve_client import SessionClient;"
            "c = SessionClient(sys.argv[1:]); print(c.process.pid, flush=True); time.sleep(60)",
            *command,
        ],
        stdout=subprocess.PIPE,
        cwd=Path(__file__).parent,
    )
    assert parent.stdout is not None
    child_pid = int(parent.stdout.readline())
    os.kill(parent.pid, signal.SIGKILL)
    parent.wait()
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline:
        try:
            os.kill(child_pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.02)
    else:
        raise AssertionError("the session outlived its parent")
    print("parent killed: the session exited with it")


if __name__ == "__main__":
    main(sys.argv[1:])
