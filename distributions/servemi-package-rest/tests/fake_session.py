"""A stand-in for ``<pkg> serve --stdio``: the frames of MVP-V-010 with canned answers.

``FAKE_LOG`` names a file that gets one line per frame received; ``FAKE_START=fail`` answers the start
with an error frame and exits 3. ``FAKE_CONTROL`` names a file whose text is taken for the next request's. A request that contains ``crash`` kills the process (exit 7), ``noisy``
writes 10 MB to stderr first, ``broken`` answers a model error, ``print`` prints to stdout.
"""

import json
import os
import sys

if sys.platform == "linux":  # like the real session: die with the thread that started us
    import ctypes
    import signal

    ctypes.CDLL(None, use_errno=True).prctl(1, signal.SIGTERM)
frames = os.fdopen(os.dup(1), "wb")
os.dup2(2, 1)
sys.stdout = sys.stderr
stdin = sys.stdin.buffer


def send(kind, document):
    body = json.dumps(document).encode()
    frames.write(f"{kind} application/json {len(body)}\n".encode() + body)
    frames.flush()


if os.environ.get("FAKE_START") == "fail":
    send("error", {"error": {"code": "environment_error", "message": "no weights", "errors": []}})
    raise SystemExit(3)
send(
    "ready",
    {"wire_format": "1", "package": "m", "version": "1", "metadata": {"package": "m", "version": "1"}},
)
while True:
    header = stdin.readline()
    if not header:
        raise SystemExit(0)
    kind, _, length = header.decode().split()
    body = stdin.read(int(length))
    with open(os.environ["FAKE_LOG"], "a") as log:
        log.write(kind + "\n")
    action = body
    control = os.environ.get("FAKE_CONTROL")
    if control and os.path.exists(control):  # the next request does what the file says, once
        action = open(control, "rb").read()
        os.remove(control)
    if b"crash" in action:
        os._exit(7)
    if b"noisy" in action:
        sys.stderr.write("x" * (10 * 1024 * 1024))
        sys.stderr.flush()
    if b"broken" in action:
        send("error", {"error": {"code": "model_error", "message": "boom", "errors": []}})
    else:
        send("result", {"outputs": {"y": 1}})
