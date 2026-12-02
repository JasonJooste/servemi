"""The serve session (MVP-V-010, MVP-D-016): length-prefixed frames on stdin and stdout.

Every frame, in both directions, is one ASCII header line and a body::

    <type> <media-type> <length>\\n<body: length bytes>

fd 1 is the frame channel; everything else that writes to stdout (the model's ``print``) goes to
stderr, and the session ends when its parent does (R-REL-004).
"""

from __future__ import annotations

import ctypes
import os
import signal
import sys
from collections.abc import Callable
from typing import Any, BinaryIO

from . import codec_json as codec
from .wire import InternalFailure, InvalidInput, WireError, dumps, error_document

__all__ = ["ProtocolError", "read_frame", "serve_stdio", "write_frame"]

PR_SET_PDEATHSIG = 1


class ProtocolError(Exception):
    """A frame that doesn't follow the format."""


def read_frame(stream: BinaryIO) -> tuple[str, bytes] | None:
    """``(type, body)``, or None at the end of input on a frame boundary."""
    header = stream.readline()
    if not header:
        return None
    if not header.endswith(b"\n"):
        raise ProtocolError("truncated header")
    try:
        kind, media_type, length = header[:-1].decode("ascii").split(" ")
        size = int(length)
    except ValueError as error:
        raise ProtocolError(f"malformed header {header!r}") from error
    if size < 0 or media_type != codec.MEDIA_TYPE:
        raise ProtocolError(f"malformed header {header!r}")
    body = stream.read(size)
    if len(body) != size:
        raise ProtocolError("truncated body")
    return kind, body


def write_frame(stream: BinaryIO, kind: str, body: bytes) -> None:
    stream.write(f"{kind} {codec.MEDIA_TYPE} {len(body)}\n".encode("ascii") + body)
    stream.flush()


def _die_with_parent() -> None:
    """Ask the kernel to SIGTERM this process when its parent exits."""
    parent = os.getppid()
    try:
        libc = ctypes.CDLL(None, use_errno=True)
        failed = libc.prctl(PR_SET_PDEATHSIG, signal.SIGTERM) != 0
    except (OSError, AttributeError):
        return  # not Linux: the parent's exit closes stdin, which also ends the session
    if failed:
        return
    if os.getppid() != parent:  # the parent exited before prctl took effect
        raise SystemExit(0)


def _error_frame(stream: BinaryIO, error: WireError) -> None:
    write_frame(stream, "error", dumps(error_document(error)).encode("utf-8"))


def serve_stdio(
    make_model: Callable[[], Any],
    answer: Callable[..., bytes],
    metadata: dict[str, Any],
    stdin: BinaryIO | None = None,
) -> int:
    """Run a session until stdin closes; returns the exit code. ``make_model`` builds the model
    once, ``answer(model, body, batch=…)`` turns one request document into its response document,
    and ``metadata`` goes into the ``ready`` frame."""
    frames_out = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    sys.stdout = sys.stderr
    frames_in = stdin if stdin is not None else sys.stdin.buffer
    _die_with_parent()
    try:
        model = make_model()
    except WireError as error:
        _error_frame(frames_out, error)
        return error.exit_code
    except Exception as error:  # a bug in the package itself
        failure = InternalFailure(f"{type(error).__name__}: {error}")
        _error_frame(frames_out, failure)
        return failure.exit_code
    ready = {
        "wire_format": "1",
        "package": metadata["package"],
        "version": metadata["version"],
        "metadata": metadata,
    }
    write_frame(frames_out, "ready", dumps(ready).encode("utf-8"))
    while True:
        try:
            frame = read_frame(frames_in)
        except ProtocolError as error:
            _error_frame(frames_out, InvalidInput(str(error)))
            return 2
        if frame is None:
            return 0
        kind, body = frame
        if kind not in ("predict", "predict_batch"):
            _error_frame(frames_out, InvalidInput(f"unknown frame type {kind!r}"))
            return 2
        try:
            write_frame(frames_out, "result", answer(model, body, batch=kind == "predict_batch"))
        except WireError as error:
            _error_frame(frames_out, error)
        except Exception as error:
            _error_frame(frames_out, InternalFailure(f"{type(error).__name__}: {error}"))
