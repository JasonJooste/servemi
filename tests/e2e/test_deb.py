"""The deb packager with a real container (R-FUNC-PKG-007, R-FUNC-PKG-017, R-FUNC-PKG-016): needs docker or
podman, ``uv`` and network access (the deb downloads uv and the interpreter when it installs)."""

from __future__ import annotations

import subprocess
import sys

import pytest

from servemi_package_deb.testing import IMAGE, container_runtime, find_links_mounts

PACKAGE_CONFIG = """\
deb:
  release: noble
  arch: amd64
  maintainer: "Ada <ada@example.org>"
  package_source: {wheels: "file:///srv/wheels"}
"""

LIFECYCLE = """
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq >/dev/null
export SERVEMI_DEB_WHEELS=/dist
apt-get install -y -qq /dist/servemi-model-shout_1.0.0_amd64.deb >/dev/null 2>&1
test -x /usr/bin/servemi-model-shout && echo "on PATH"
test -f /etc/servemi-model-shout/config.yaml && echo "config written"
test -d /opt/servemi-model-shout/python && test -f /opt/servemi-model-shout/share/pylock.toml && echo "installed under /opt/servemi-model-shout"
servemi-model-shout predict --input-json /dist/request.json | grep -q '"HI"' && echo "predicts"

PY="$(ls /opt/servemi-model-shout/python/*/bin/python3 | head -n 1)"
test -f "$("$PY" -c 'import sysconfig; print(sysconfig.get_path("stdlib"))')/EXTERNALLY-MANAGED" && echo "marked"
if /opt/servemi-model-shout/bin/uv pip install --python "$PY" six 2> /tmp/refused; then echo "NOT REFUSED"; fi
grep -q "belongs to the servemi-model-shout package" /tmp/refused && echo "refused with the message"

echo "# mine" >> /etc/servemi-model-shout/config.yaml
dpkg-reconfigure servemi-model-shout >/dev/null 2>&1
grep -q "# mine" /etc/servemi-model-shout/config.yaml && echo "config kept"
test -x /usr/bin/servemi-model-shout && echo "reconfigured"

apt-get remove -y -qq servemi-model-shout >/dev/null 2>&1
test ! -e /opt/servemi-model-shout && test ! -e /usr/bin/servemi-model-shout && test -f /etc/servemi-model-shout/config.yaml && echo "removed"
apt-get install -y -qq /dist/servemi-model-shout_1.0.0_amd64.deb >/dev/null 2>&1
apt-get purge -y -qq servemi-model-shout >/dev/null 2>&1
test ! -e /opt/servemi-model-shout && test ! -e /etc/servemi-model-shout && test ! -e /usr/bin/servemi-model-shout && echo "purged"
"""

pytestmark = pytest.mark.skipif(container_runtime() is None, reason="no container runtime")


def test_a_deb_installs_runs_reinstalls_and_purges_cleanly(work):
    model, config = work.write_model()
    package_config = work.root / "package-config.yaml"
    package_config.write_text(PACKAGE_CONFIG)
    assert work.servemi("import", "python", model, "--config", config).returncode == 0
    spec = next((work.root / "specs" / "shout").glob("2*"))
    packaged = work.servemi("package", spec, "--packager", "deb", "--package-config", package_config)
    assert packaged.returncode == 0, packaged.stderr
    (run,) = work.runs("deb")
    dist = run / "dist"
    (dist / "request.json").write_text('{"inputs": {"text": "hi"}, "parameters": {}}')
    runtime = container_runtime()
    result = subprocess.run(
        [
            runtime,
            "run",
            "--rm",
            "-v",
            f"{dist}:/dist:ro",
            *find_links_mounts(work.env),
            IMAGE,
            "sh",
            "-c",
            LIFECYCLE,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    lines = result.stdout.splitlines()
    for expected in (
        "on PATH",
        "config written",
        "installed under /opt/servemi-model-shout",
        "predicts",
        "marked",
        "refused with the message",
        "config kept",
        "reconfigured",
        "removed",
        "purged",
    ):
        assert expected in lines, result.stdout + result.stderr
    assert "NOT REFUSED" not in lines


def test_a_deb_is_tested_and_the_result_recorded(work):
    model, config = work.write_model()
    package_config = work.root / "package-config.yaml"
    package_config.write_text(PACKAGE_CONFIG)
    assert work.servemi("import", "python", model, "--config", config).returncode == 0
    spec = next((work.root / "specs" / "shout").glob("2*"))
    assert (
        work.servemi("package", spec, "--packager", "deb", "--package-config", package_config).returncode == 0
    )
    (run,) = work.runs("deb")
    done = work.servemi("package", "test", run / "dist" / "servemi-model-shout_1.0.0_amd64.deb")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "servemi-model-shout_1.0.0_amd64.deb: passed" in done.stdout and "passed example-1" in done.stdout
    assert "status: passed" in (run / "test-result.yaml").read_text()


APT_CHECK = """
set -eu
echo "deb [trusted=yes] file:/archive/apt ./" > /etc/apt/sources.list.d/archive.list
apt-get update -qq >/dev/null 2>&1
apt-cache policy servemi-model-shout | grep -q "Candidate: 1.0.0" && echo "candidate"
apt-get install -s servemi-model-shout | grep -q "^Inst servemi-model-shout" && echo "installable"
"""


def test_a_published_deb_is_usable_as_a_flat_apt_repository(work):
    model, config = work.write_model()
    package_config = work.root / "package-config.yaml"
    package_config.write_text(PACKAGE_CONFIG)
    assert work.servemi("import", "python", model, "--config", config).returncode == 0
    spec = next((work.root / "specs" / "shout").glob("2*"))
    assert (
        work.servemi("package", spec, "--packager", "deb", "--package-config", package_config).returncode == 0
    )
    (run,) = work.runs("deb")
    deb = run / "dist" / "servemi-model-shout_1.0.0_amd64.deb"
    assert work.servemi("package", "test", deb).returncode == 0
    archive = work.root / "archive"
    done = subprocess.run(
        [sys.executable, "-m", "servemi_archive", "publish", str(deb), "--archive", str(archive)],
        cwd=work.root,
        env=work.env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    result = subprocess.run(
        [container_runtime(), "run", "--rm", "-v", f"{archive}:/archive:ro", IMAGE, "sh", "-c", APT_CHECK],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.stdout.splitlines() == ["candidate", "installable"], result.stdout + result.stderr
