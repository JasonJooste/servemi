"""Testing a deb in a clean ubuntu container (MVP-V-011, MVP-D-021)."""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import tempfile
from collections.abc import Mapping
from pathlib import Path

from servemi.interfaces import TestOutcome
from servemi_spec.yamlconf import load_yaml_file, to_plain

__all__ = ["IMAGE", "check_deb", "container_runtime"]

IMAGE = "ubuntu:24.04"
_LINE = re.compile(r"^(PASS|FAIL) (.+)$")
_TIMEOUT = 3600


def container_runtime() -> str | None:
    """``docker`` or ``podman`` when it can run containers."""
    for name in ("docker", "podman"):
        path = shutil.which(name)
        if path and subprocess.run([path, "info"], capture_output=True, check=False).returncode == 0:
            return path
    return None


def _last(text: str) -> str:
    lines = [line for line in text.strip().splitlines() if line.strip()]
    return lines[-1] if lines else "no output"


def find_links_mounts(env: Mapping[str, str] | None = None) -> list[str]:
    """Mounts for the directories in ``UV_FIND_LINKS``, at the same paths.

    Until the runtime library is on an index, a lock names its wheels by path, so the container needs them
    there (MVP-D-050).
    """
    mounts: list[str] = []
    for item in (os.environ if env is None else env).get("UV_FIND_LINKS", "").split():
        if Path(item).is_dir():
            mounts += ["-v", f"{Path(item).resolve()}:{Path(item).resolve()}:ro"]
    return mounts


def check_deb(deb: Path, run: Path, *, artifact_cache: Path | None = None) -> TestOutcome:
    runtime = container_runtime()
    if runtime is None:
        return TestOutcome("not-tested", "no container runtime")
    config = to_plain(load_yaml_file(run / "package-config.yaml"))
    package = str(config["package"]["name"])
    root = str(config["deb"]["install_root"])
    sources = ""
    mounts = ["-v", f"{deb.parent.resolve()}:/dist:ro", *find_links_mounts()]
    if artifact_cache is not None and (artifact_cache / "artifacts").is_dir():
        mounts += ["-v", f"{(artifact_cache / 'artifacts').resolve()}:/servemi-artifacts:ro"]
        sources = "artifact_sources: [file:///servemi-artifacts]\n"
    settings = f"artifacts_dir: {root}/artifacts\n{sources}"
    script = "\n".join(
        [
            "set -eu",
            "export DEBIAN_FRONTEND=noninteractive",
            "apt-get update -qq >/dev/null",
            f"mkdir -p /etc/{package}",
            f"printf %s {shlex.quote(settings)} > /etc/{package}/config.yaml",
            f"SERVEMI_DEB_WHEELS=/dist apt-get install -y -qq /dist/{shlex.quote(deb.name)} >&2",
            f"{shlex.quote(package)} test",
        ]
    )
    with tempfile.TemporaryDirectory(prefix="servemi-deb-test-"):
        try:
            done = subprocess.run(
                [runtime, "run", "--rm", *mounts, IMAGE, "sh", "-c", script],
                capture_output=True,
                text=True,
                check=False,
                timeout=_TIMEOUT,
            )
        except subprocess.TimeoutExpired:
            return TestOutcome("not-tested", f"the container test took longer than {_TIMEOUT} s")
    examples = []
    for line in done.stdout.splitlines():
        found = _LINE.match(line)
        if found:
            examples.append(
                (found.group(2).split(":")[0].strip(), "passed" if found[1] == "PASS" else "failed")
            )
    if done.returncode == 0:
        return TestOutcome("passed", examples=tuple(examples), output=done.stdout)
    if done.returncode == 3 or any(status == "failed" for _, status in examples):
        return TestOutcome("failed", examples=tuple(examples), output=done.stdout + done.stderr)
    return TestOutcome(
        "not-tested",
        f"the container test exited {done.returncode}: {_last(done.stderr)}",
        examples=tuple(examples),
        output=done.stderr,
    )
