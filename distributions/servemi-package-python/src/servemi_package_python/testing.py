"""Testing a wheel in a clean environment (MVP-V-011): no ServeMI in it, the lock, ``fetch``, ``test``."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

from servemi.errors import ServemiError
from servemi.interfaces import TestOutcome
from servemi.packaging.uv import run_uv
from servemi_spec.names import distribution_name
from servemi_spec.yamlconf import load_yaml_file, to_plain

__all__ = ["check_wheel"]

_LINE = re.compile(r"^(PASS|FAIL) (.+)$")


def _target_python(lock: Path) -> str:
    """``major.minor`` of the Python the lock was resolved for (``uv`` finds or fetches it)."""
    data = tomllib.loads(lock.read_text(encoding="utf-8"))
    version = str(data["tool"]["servemi"]["inputs"]["python"])
    return ".".join(version.split(".")[:2])


def _isolated(home: Path) -> dict[str, str]:
    """The environment of the package's own commands: nothing of the user's config reaches them."""
    env = {k: v for k, v in os.environ.items() if "__" not in k or not k.isupper()}
    env.update(
        HOME=str(home),
        XDG_CONFIG_HOME=str(home / "config"),
        XDG_CACHE_HOME=str(home / "cache"),
        XDG_DATA_HOME=str(home / "data"),
    )
    env.pop("PYTHONPATH", None)
    return env


def _last(text: str) -> str:
    lines = [line for line in text.strip().splitlines() if line.strip()]
    return lines[-1] if lines else "no output"


def check_wheel(wheel: Path, run: Path, *, artifact_cache: Path | None = None) -> TestOutcome:
    package = distribution_name(str(to_plain(load_yaml_file(run / "package-config.yaml"))["package"]["name"]))
    lock = run / "pylock.toml"
    work = Path(tempfile.mkdtemp(prefix="servemi-test-"))
    try:
        venv = work / "venv"
        try:
            run_uv(["venv", "--python", _target_python(lock), "--no-progress", str(venv)])
            python = str(venv / "bin" / "python")
            run_uv(["pip", "install", "--python", python, "--no-progress", "-r", str(lock)])
            run_uv(["pip", "install", "--python", python, "--no-progress", "--no-deps", str(wheel)])
        except ServemiError as error:
            return TestOutcome(
                "not-tested", f"the test environment could not be created: {error.messages[-1]}"
            )
        env = _isolated(work / "home")
        artifacts = work / "artifacts"
        command = [str(venv / "bin" / package), "--artifacts-dir", str(artifacts)]
        fetch = command.copy()
        if artifact_cache is not None:
            fetch += ["--artifact-sources", f"[{(artifact_cache / 'artifacts').resolve().as_uri()}]"]
        fetched = subprocess.run([*fetch, "fetch"], env=env, capture_output=True, text=True, check=False)
        if fetched.returncode != 0:
            return TestOutcome("not-tested", f"fetch failed: {_last(fetched.stderr)}", output=fetched.stderr)
        tested = subprocess.run([*command, "test"], env=env, capture_output=True, text=True, check=False)
        examples = []
        for line in tested.stdout.splitlines():
            found = _LINE.match(line)
            if found:
                examples.append(
                    (found.group(2).split(":")[0].strip(), "passed" if found[1] == "PASS" else "failed")
                )
        if tested.returncode == 0:
            return TestOutcome("passed", examples=tuple(examples), output=tested.stdout)
        if tested.returncode == 3 or any(status == "failed" for _, status in examples):
            return TestOutcome("failed", examples=tuple(examples), output=tested.stdout + tested.stderr)
        return TestOutcome(
            "not-tested",
            f"the package's test exited {tested.returncode}: {_last(tested.stderr)}",
            examples=tuple(examples),
            output=tested.stderr,
        )
    finally:
        shutil.rmtree(work, ignore_errors=True)
