# SPDX-License-Identifier: MIT-0
"""The client of a serve session (MVP-V-010): starts the model's process and speaks its frames.

A frame is one ASCII header line and a body: ``<type> <media-type> <length>\\n<body>``. The client
reads the process's stderr on a thread into a log, and turns the end of its stdout into
:class:`SessionExited` ("serve session exited (code n)"), so a model that dies mid-request is an
error of that request and not a hang (R-REL-001).
"""

from __future__ import annotations

import json
import logging
import subprocess
import threading
from collections.abc import Mapping, Sequence
from typing import Any

__all__ = ["MEDIA_TYPE", "SessionClient", "SessionExited", "SessionFailed", "SessionProtocolError"]

MEDIA_TYPE = "application/json"
log = logging.getLogger("servemi.rest.session")


class SessionExited(Exception):
    """The session's process ended before it answered."""

    def __init__(self, returncode: int | None) -> None:
        self.returncode = returncode
        super().__init__(f"serve session exited (code {returncode})")


class SessionFailed(Exception):
    """The session answered its start with an ``error`` frame (it could not load the model)."""

    def __init__(self, document: Mapping[str, Any], returncode: int | None) -> None:
        self.document = document
        self.returncode = returncode
        error = document.get("error", {}) if isinstance(document, Mapping) else {}
        super().__init__(str(error.get("message", "the session failed to start")))


class SessionProtocolError(Exception):
    """The process sent something that is not a frame."""


class SessionClient:
    def __init__(self, command: Sequence[str], env: Mapping[str, str] | None = None) -> None:
        self.command = list(command)
        self.env = dict(env) if env is not None else None
        self.process: subprocess.Popen[bytes] | None = None
        self._stderr: threading.Thread | None = None

    # -- the process --------------------------------------------------------------------------

    def _spawn(self) -> subprocess.Popen[bytes]:
        try:
            process = subprocess.Popen(
                self.command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=self.env,
            )
        except OSError as error:
            raise SessionProtocolError(f"can't start {self.command[0]!r}: {error}") from error
        self._stderr = threading.Thread(target=self._drain, args=(process,), daemon=True)
        self._stderr.start()
        return process

    @staticmethod
    def _drain(process: subprocess.Popen[bytes]) -> None:
        assert process.stderr is not None
        for line in process.stderr:
            log.info(line.decode("utf-8", "replace").rstrip("\n"))

    def _exited(self) -> SessionExited:
        process = self.process
        assert process is not None
        try:
            code = process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            code = process.wait()
        return SessionExited(code)

    # -- frames -------------------------------------------------------------------------------

    def _read(self) -> tuple[str, bytes] | None:
        assert self.process is not None and self.process.stdout is not None
        header = self.process.stdout.readline()
        if not header:
            return None
        if not header.endswith(b"\n"):
            return None  # the process died in the middle of a header
        try:
            kind, media_type, length = header[:-1].decode("ascii").split(" ")
            size = int(length)
        except ValueError:
            raise SessionProtocolError(f"malformed frame header {header!r}") from None
        if size < 0 or media_type != MEDIA_TYPE:
            raise SessionProtocolError(f"malformed frame header {header!r}")
        body = self.process.stdout.read(size)
        if len(body) != size:
            return None
        return kind, body

    def _write(self, kind: str, body: bytes) -> None:
        assert self.process is not None and self.process.stdin is not None
        self.process.stdin.write(f"{kind} {MEDIA_TYPE} {len(body)}\n".encode("ascii") + body)
        self.process.stdin.flush()

    # -- the session --------------------------------------------------------------------------

    def start(self) -> dict[str, Any]:
        """Start the process and wait for ``ready``; its body (with the model's metadata) is returned."""
        self.process = self._spawn()
        frame = self._read()
        if frame is None:
            raise self._exited()
        kind, body = frame
        if kind == "ready":
            return json.loads(body)
        returncode = self._exited().returncode
        if kind == "error":
            raise SessionFailed(json.loads(body), returncode)
        raise SessionProtocolError(f"expected a ready frame, got {kind!r}")

    def request(self, kind: str, body: bytes) -> tuple[str, bytes]:
        """Send one ``predict`` or ``predict_batch`` frame; the answer is ``("result"|"error", body)``."""
        if self.process is None:
            raise SessionProtocolError("the session is not started")
        try:
            self._write(kind, body)
        except (BrokenPipeError, ValueError):  # the process is gone: stdin is closed
            raise self._exited() from None
        frame = self._read()
        if frame is None:
            raise self._exited()
        return frame

    @property
    def alive(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def close(self) -> int | None:
        """End the session: close stdin and give the process a second to exit, then stop it."""
        process = self.process
        if process is None:
            return None
        try:
            if process.stdin and not process.stdin.closed:
                process.stdin.close()
        except OSError:
            pass
        try:
            return process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            process.terminate()
            try:
                return process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                return process.wait()
