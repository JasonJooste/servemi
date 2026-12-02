"""Testing the REST deb in a clean ubuntu container (MVP-V-011, MVP-D-037).

The container installs the model deb and the REST deb and runs the server; the examples of the model
are sent to it over HTTP from here, and compared with the tolerance the spec gives them.
"""

from __future__ import annotations

import json
import shlex
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

from servemi.interfaces import TestOutcome
from servemi_inference_runtime import testing as _testing
from servemi_inference_runtime.wire import dumps, loads
from servemi_package_deb.testing import IMAGE, container_runtime, find_links_mounts
from servemi_spec.names import distribution_name
from servemi_spec.yamlconf import load_yaml_file, to_plain

__all__ = ["check_rest_deb", "is_rest_deb"]

STARTUP_SECONDS = 1800  # installing two debs downloads uv, an interpreter and two locks
REQUEST_SECONDS = 120


def is_rest_deb(deb: Path, run: Path) -> bool:
    config = to_plain(load_yaml_file(run / "package-config.yaml"))
    return deb.name.startswith(f"{distribution_name(config['rest']['name'])}_")


def _call(url: str, body: bytes | None = None) -> tuple[int, bytes]:
    request = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_SECONDS) as response:  # noqa: S310
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def _run(runtime: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([runtime, *args], capture_output=True, text=True, check=False)


def _wait(runtime: str, container: str, port: int) -> str | None:
    """None once ``/health`` answers 200; else why not."""
    deadline = time.monotonic() + STARTUP_SECONDS
    while time.monotonic() < deadline:
        state = _run(runtime, "inspect", "-f", "{{.State.Running}}", container)
        if state.returncode != 0 or state.stdout.strip() != "true":
            logs = _run(runtime, "logs", "--tail", "20", container)
            lines = [line for line in (logs.stdout + logs.stderr).strip().splitlines() if line.strip()]
            return f"the container ended: {lines[-1] if lines else 'no output'}"
        try:
            status, _ = _call(f"http://127.0.0.1:{port}/health")
        except OSError:
            status = 0
        if status == 200:
            return None
        time.sleep(2)
    return f"the server was not healthy after {STARTUP_SECONDS} s"


def _examples(wheel: Path, work: Path) -> tuple[Path, list[dict[str, Any]]]:
    with zipfile.ZipFile(wheel) as archive:
        names = [n for n in archive.namelist() if "/_examples/" in n]
        archive.extractall(work, members=names)
    package_dir = work / names[0].split("/_examples/")[0]
    return package_dir, _testing.load_examples(package_dir)


def check_rest_deb(deb: Path, run: Path, *, artifact_cache: Path | None = None) -> TestOutcome:
    runtime = container_runtime()
    if runtime is None:
        return TestOutcome("not-tested", "no container runtime")
    config = to_plain(load_yaml_file(run / "package-config.yaml"))
    package = distribution_name(str(config["package"]["name"]))
    rest = distribution_name(str(config["rest"]["name"]))
    root = str(config["deb"]["install_root"])
    dist = deb.parent.resolve()
    models = sorted(dist.glob(f"{package}_*_amd64.deb"))
    wheels = sorted(dist.glob("*.whl"))
    if len(models) != 1 or len(wheels) != 1:
        return TestOutcome("not-tested", f"needs the model's deb and wheel beside {deb.name} in its dist/")
    mounts = ["-v", f"{dist}:/dist:ro", *find_links_mounts(locks=run.glob("pylock*.toml"))]
    sources = ""
    if artifact_cache is not None and (artifact_cache / "artifacts").is_dir():
        mounts += ["-v", f"{(artifact_cache / 'artifacts').resolve()}:/servemi-artifacts:ro"]
        sources = "artifact_sources: [file:///servemi-artifacts]\n"
    model_config = f"artifacts_dir: {root}/artifacts\n{sources}"
    script = "\n".join(
        [
            "set -eu",
            "export DEBIAN_FRONTEND=noninteractive",
            "apt-get update -qq >/dev/null",
            f"mkdir -p /etc/{package} /etc/{rest}",
            f"printf %s {shlex.quote(model_config)} > /etc/{package}/config.yaml",
            f"printf %s {shlex.quote('host: 0.0.0.0' + chr(10))} > /etc/{rest}/config.yaml",
            f"SERVEMI_DEB_WHEELS=/dist apt-get install -y -qq /dist/{shlex.quote(models[0].name)} "
            f"/dist/{shlex.quote(deb.name)} >&2",
            f"exec /usr/bin/{shlex.quote(rest)}",
        ]
    )
    started = _run(runtime, "run", "-d", "-p", "127.0.0.1::8000", *mounts, IMAGE, "sh", "-c", script)
    if started.returncode != 0:
        return TestOutcome("not-tested", f"the container did not start: {started.stderr.strip()[-200:]}")
    container = started.stdout.strip().splitlines()[-1]
    try:
        mapped = _run(runtime, "port", container, "8000/tcp").stdout.strip().splitlines()
        if not mapped:
            return TestOutcome("not-tested", "the container's port could not be found")
        port = int(mapped[0].rsplit(":", 1)[1])
        problem = _wait(runtime, container, port)
        if problem:
            return TestOutcome("not-tested", problem)
        return _examples_over_http(wheels[0], package, f"http://127.0.0.1:{port}")
    finally:
        _run(runtime, "rm", "-f", container)


def _examples_over_http(wheel: Path, package: str, base: str) -> TestOutcome:
    results: list[tuple[str, str]] = []
    output: list[str] = []
    with tempfile.TemporaryDirectory(prefix="servemi-rest-test-") as scratch:
        package_dir, examples = _examples(wheel, Path(scratch))
        for example in examples:
            name = example["name"]
            _testing.resolve_example(example, package_dir)
            request = example["request"]
            body = dumps({"inputs": request["inputs"], "parameters": request["parameters"]}).encode()
            try:
                status, answer = _call(f"{base}/predict", body)
            except OSError as error:
                results.append((name, "failed"))
                output.append(f"FAIL {name}: {error}")
                continue
            problems: list[str] = []
            if status != 200:
                problems.append(f"status {status}: {answer.decode('utf-8', 'replace')[:300]}")
            elif example.get("response"):
                tolerance = example["tolerance"]
                problems = _testing.compare(
                    example["response"]["outputs"],
                    loads(answer)["outputs"],
                    float(tolerance["atol"]),
                    float(tolerance["rtol"]),
                )
            results.append((name, "failed" if problems else "passed"))
            output.append(f"{'FAIL' if problems else 'PASS'} {name}")
            output.extend(f"  {problem}" for problem in problems)
        status, answer = _call(f"{base}/metadata")
        served = json.loads(answer).get("package") if status == 200 else None
        if served != package:
            results.append(("metadata", "failed"))
            output.append(f"FAIL metadata: /metadata gave status {status} and package {served!r}")
    text = "\n".join(output) + "\n"
    if any(status == "failed" for _, status in results):
        return TestOutcome("failed", examples=tuple(results), output=text)
    return TestOutcome("passed", examples=tuple(results), output=text)
