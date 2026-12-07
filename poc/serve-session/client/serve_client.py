"""A client of the serve-session protocol (design MVP-V-010): standard library only."""

import json
import subprocess
import threading
from collections.abc import Sequence

MEDIA_TYPE = "application/json"


class SessionExited(Exception):
    """The session's process ended before the answer arrived."""

    def __init__(self, returncode: int | None) -> None:
        super().__init__(f"serve session exited (code {returncode})")
        self.returncode = returncode


class SessionClient:
    def __init__(self, command: Sequence[str]) -> None:
        self.process = subprocess.Popen(
            list(command), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        self.stderr_lines: list[bytes] = []
        # Drain stderr continuously, or a chatty model would block on a full pipe (R-REL-004).
        self._drain = threading.Thread(target=self._drain_stderr, daemon=True)
        self._drain.start()
        kind, body = self._read_frame()
        if kind != "ready":
            raise RuntimeError(f"expected a ready frame, got {kind!r}")
        self.ready = json.loads(body)

    def _drain_stderr(self) -> None:
        assert self.process.stderr is not None
        for line in self.process.stderr:
            self.stderr_lines.append(line)

    def _read_frame(self) -> tuple[str, bytes]:
        assert self.process.stdout is not None
        header = self.process.stdout.readline()
        if not header:
            raise SessionExited(self.process.wait())
        kind, media_type, length = header[:-1].decode("ascii").split(" ")
        assert media_type == MEDIA_TYPE, media_type
        body = self.process.stdout.read(int(length))
        if len(body) != int(length):
            raise SessionExited(self.process.wait())
        return kind, body

    def call(self, kind: str, request: dict) -> dict:
        assert self.process.stdin is not None
        body = json.dumps(request).encode()
        try:
            self.process.stdin.write(f"{kind} {MEDIA_TYPE} {len(body)}\n".encode("ascii") + body)
            self.process.stdin.flush()
        except BrokenPipeError:
            raise SessionExited(self.process.wait()) from None
        reply_kind, reply = self._read_frame()
        if reply_kind not in ("result", "error"):
            raise RuntimeError(f"unexpected frame {reply_kind!r}")
        return {"frame": reply_kind, **json.loads(reply)}

    def close(self, timeout: float = 1.0) -> int:
        """Close stdin and wait for the session to end; return its exit code."""
        assert self.process.stdin is not None
        self.process.stdin.close()
        code = self.process.wait(timeout=timeout)
        self._drain.join(timeout=timeout)
        return code
