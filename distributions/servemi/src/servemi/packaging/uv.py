"""Running uv (R-FUNC-PKG-005, MVP-D-019): the one place ServeMI starts it."""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from servemi.errors import EXIT_ENVIRONMENT, ServemiError

log = logging.getLogger("servemi")

__all__ = ["run_uv", "uv_command", "uv_version"]


def uv_command() -> list[str]:
    """``uv`` on the path, else the one installed with ServeMI (``python -m uv``)."""
    found = shutil.which("uv")
    if found:
        return [found]
    probe = subprocess.run([sys.executable, "-m", "uv", "--version"], capture_output=True, check=False)
    if probe.returncode == 0:
        return [sys.executable, "-m", "uv"]
    raise ServemiError(
        "uv is not installed (install it from https://docs.astral.sh/uv/)", exit_code=EXIT_ENVIRONMENT
    )


def uv_version() -> str:
    out = subprocess.run([*uv_command(), "--version"], capture_output=True, text=True, check=False).stdout
    return out.split()[1] if out.split()[1:] else "unknown"


def run_uv(
    args: Sequence[str], *, cwd: Path | None = None, env: Mapping[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run ``uv <args>``; a failure is an environment error carrying uv's own message."""
    command = [*uv_command(), *args]
    log.debug("running " + " ".join(command))
    result = subprocess.run(
        command, cwd=cwd, env=None if env is None else dict(env), capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip().splitlines()
        raise ServemiError(
            [
                f"uv {args[0]} {args[1] if len(args) > 1 and not args[1].startswith('-') else ''}".rstrip()
                + " failed:",
                *detail[-12:],
            ],
            exit_code=EXIT_ENVIRONMENT,
        )
    return result
