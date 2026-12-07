"""Testing a deb in a clean ubuntu container (MVP-V-011, MVP-D-021)."""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import tempfile
from collections.abc import Iterable, Mapping
from pathlib import Path
from urllib.parse import unquote

from servemi.interfaces import TestOutcome
from servemi_spec.names import distribution_name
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


_LOCAL_WHEEL = re.compile(r'url = "file://([^"]+\.whl)"')


def find_links_mounts(env: Mapping[str, str] | None = None, locks: Iterable[Path] = ()) -> list[str]:
    """Mounts for the directories in ``UV_FIND_LINKS`` and those of the local wheels ``locks`` name, at
    the same paths.

    Until the runtime library is on an index, a lock names its wheels by path, so the container needs them
    there (MVP-D-050); a lock made from ServeMI's own local wheels names a directory in the cache, which
    ``UV_FIND_LINKS`` doesn't list (MVP-D-053).
    """
    found: list[Path] = []
    for item in (os.environ if env is None else env).get("UV_FIND_LINKS", "").split():
        found.append(Path(item))
    for lock in locks:
        for match in _LOCAL_WHEEL.finditer(lock.read_text(encoding="utf-8")):
            found.append(Path(unquote(match.group(1))).parent)
    mounts: list[str] = []
    for directory in dict.fromkeys(p.resolve() for p in found if p.is_dir()):
        mounts += ["-v", f"{directory}:{directory}:ro"]
    return mounts


def check_deb(deb: Path, run: Path, *, artifact_cache: Path | None = None) -> TestOutcome:
    runtime = container_runtime()
    if runtime is None:
        return TestOutcome("not-tested", "no container runtime")
    config = to_plain(load_yaml_file(run / "package-config.yaml"))
    package = distribution_name(str(config["package"]["name"]))
    root = str(config["deb"]["install_root"])
    sources = ""
    mounts = ["-v", f"{deb.parent.resolve()}:/dist:ro", *find_links_mounts(locks=run.glob("pylock*.toml"))]
    if artifact_cache is not None and (artifact_cache / "artifacts").is_dir():
        mounts += ["-v", f"{(artifact_cache / 'artifacts').resolve()}:/servemi-artifacts:ro"]
        sources = "artifact_sources: [file:///servemi-artifacts]\n"
    config = f"artifacts_dir: {root}/artifacts\n{sources}"
    script = "\n".join(
        [
            "set -eu",
            "export DEBIAN_FRONTEND=noninteractive",
            "apt-get update -qq >/dev/null",
            f"mkdir -p /etc/{package}",
            f"printf %s {shlex.quote(config)} > /etc/{package}/config.yaml",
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
