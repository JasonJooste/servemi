"""The serve session of the POC (design MVP-V-010, MVP-D-016).

Every frame, in both directions, is one ASCII header line and a body::

    <type> <media-type> <length>\\n<body: length bytes>
"""

import ctypes
import json
import os
import signal
import sys
from typing import BinaryIO

MEDIA_TYPE = "application/json"
PR_SET_PDEATHSIG = 1


class ProtocolError(Exception):
    """A frame that doesn't follow the format."""


def read_frame(stream: BinaryIO) -> tuple[str, bytes] | None:
    """Return (type, body), or None on end of input at a frame boundary."""
    header = stream.readline()
    if not header:
        return None
    if not header.endswith(b"\n"):
        raise ProtocolError("truncated header")
    try:
        kind, media_type, length = header[:-1].decode("ascii").split(" ")
        size = int(length)
    except ValueError as exc:
        raise ProtocolError(f"malformed header {header!r}") from exc
    if size < 0 or media_type != MEDIA_TYPE:
        raise ProtocolError(f"malformed header {header!r}")
    body = stream.read(size)
    if len(body) != size:
        raise ProtocolError("truncated body")
    return kind, body


def write_frame(stream: BinaryIO, kind: str, body: bytes) -> None:
    stream.write(f"{kind} {MEDIA_TYPE} {len(body)}\n".encode("ascii") + body)
    stream.flush()


def _die_with_parent() -> None:
    """Ask the kernel to SIGTERM this process when its parent exits (R-REL-004)."""
    parent = os.getppid()
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(PR_SET_PDEATHSIG, signal.SIGTERM) != 0:
        raise OSError(ctypes.get_errno(), "prctl(PR_SET_PDEATHSIG) failed")
    if os.getppid() != parent:  # the parent exited before prctl took effect
        raise SystemExit(0)


def _predict(request: dict, batch: bool) -> dict:
    """The "model": echoes its input, and prints to stdout to test that it can't corrupt the stream."""
    print("model says hello on stdout")  # must land on stderr, not in the frames
    inputs = request["inputs"]
    return {"outputs": {"echo": inputs["text"]}}


def serve_stdio() -> int:
    # fd 1 becomes the frame channel; everything else that writes to stdout goes to stderr.
    frames_out = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    frames_in = sys.stdin.buffer
    _die_with_parent()

    write_frame(
        frames_out,
        "ready",
        json.dumps({"wire_format": "1", "package": "poc-echo", "version": "0.0.0"}).encode(),
    )
    while True:
        try:
            frame = read_frame(frames_in)
        except ProtocolError as exc:
            error = {"error": {"code": "invalid_input", "message": str(exc), "errors": []}}
            write_frame(frames_out, "error", json.dumps(error).encode())
            return 2
        if frame is None:
            return 0
        kind, body = frame
        if kind not in ("predict", "predict_batch"):
            error = {"error": {"code": "invalid_input", "message": f"unknown frame {kind!r}", "errors": []}}
            write_frame(frames_out, "error", json.dumps(error).encode())
            return 2
        request = json.loads(body)
        if kind == "predict":
            result = _predict(request, batch=False)
        else:
            items = [{"inputs": {"text": text}} for text in request["inputs"]["text"]]
            result = {"outputs": {"echo": [_predict(item, batch=False)["outputs"]["echo"] for item in items]}}
        write_frame(frames_out, "result", json.dumps(result).encode())
