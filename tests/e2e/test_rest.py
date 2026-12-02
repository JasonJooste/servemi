"""The REST packager with a real container (R-REL-001, R-FUNC-PKG-009, R-INT-023, R-INT-024, R-SEC-003):
needs docker or podman, ``uv`` and network access."""

from __future__ import annotations

import subprocess

import pytest

from servemi_package_deb.testing import IMAGE, container_runtime, find_links_mounts

PACKAGE_CONFIG = """\
deb:
  release: noble
  arch: amd64
  maintainer: "Ada <ada@example.org>"
  package_source: {wheels: "file:///srv/wheels"}
"""

SCRIPT = """
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq >/dev/null
export SERVEMI_DEB_WHEELS=/dist
apt-get install -y -qq /dist/servemi-model-shout_1.0.0_amd64.deb /dist/servemi-model-shout-rest_1.0.0_amd64.deb >/dev/null 2>&1
test -x /usr/bin/servemi-model-shout-rest && echo "on PATH"
test -f /etc/servemi-model-shout-rest/config.yaml && echo "config written"
test ! -e /etc/systemd/system/multi-user.target.wants/servemi-model-shout-rest.service && echo "not enabled"
test -f /usr/lib/systemd/system/servemi-model-shout-rest.service && echo "unit installed"
dpkg-deb --field /dist/servemi-model-shout-rest_1.0.0_amd64.deb Description | grep -q "no authentication" && echo "says no authentication"

servemi-model-shout-rest > /tmp/server.log 2>&1 &
SERVER=$!
for _ in $(seq 60); do curl -sf http://127.0.0.1:8000/health >/dev/null && break; sleep 1; done
curl -sf http://127.0.0.1:8000/health | grep -q ok && echo "healthy"
curl -sf http://127.0.0.1:8000/metadata | grep -q '"package":"servemi-model-shout"' && echo "metadata"
BODY='{"inputs": {"text": "hi"}, "parameters": {}}'
CLI="$(echo "$BODY" | servemi-model-shout predict --input-json - | tr -d ' \\n')"
REST="$(curl -sf -X POST -H 'content-type: application/json' -d "$BODY" http://127.0.0.1:8000/predict | tr -d ' \\n')"
[ "$CLI" = "$REST" ] && echo "same as the command line"
CODE="$(curl -s -o /tmp/bad.json -w '%{http_code}' -X POST -H 'content-type: application/json' \\
    -d '{"inputs": {"text": 3}, "parameters": {}}' http://127.0.0.1:8000/predict)"
[ "$CODE" = 422 ] && grep -q '"inputs.text"' /tmp/bad.json && echo "invalid is 422"
curl -sf http://127.0.0.1:8000/openapi.json | grep -q '"#/components/schemas/Request"' && echo "openapi"
kill $SERVER

apt-get purge -y -qq servemi-model-shout-rest >/dev/null 2>&1
test ! -e /opt/servemi-model-shout-rest && test ! -e /etc/servemi-model-shout-rest && test ! -e /usr/bin/servemi-model-shout-rest && echo "purged"
test -x /usr/bin/servemi-model-shout && echo "model deb untouched"
"""

pytestmark = pytest.mark.skipif(container_runtime() is None, reason="no container runtime")


def packaged(work):
    model, config = work.write_model()
    package_config = work.root / "package-config.yaml"
    package_config.write_text(PACKAGE_CONFIG)
    assert work.servemi("import", "python", model, "--config", config).returncode == 0
    spec = next((work.root / "specs" / "shout").glob("2*"))
    done = work.servemi("package", spec, "--packager", "rest", "--package-config", package_config)
    assert done.returncode == 0, done.stderr
    (run,) = work.runs("rest")
    return run


def test_the_rest_deb_serves_the_model_like_the_command_line(work):
    run = packaged(work)
    dist = run / "dist"
    assert {p.name for p in dist.iterdir()} >= {
        "servemi_model_shout-1.0.0-py3-none-any.whl",
        "servemi-model-shout_1.0.0_amd64.deb",
        "servemi-model-shout-rest_1.0.0_amd64.deb",
    }
    result = subprocess.run(
        [
            container_runtime(),
            "run",
            "--rm",
            "-v",
            f"{dist}:/dist:ro",
            *find_links_mounts(work.env),
            IMAGE,
            "sh",
            "-c",
            SCRIPT,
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
        "not enabled",
        "unit installed",
        "says no authentication",
        "healthy",
        "metadata",
        "same as the command line",
        "invalid is 422",
        "openapi",
        "purged",
        "model deb untouched",
    ):
        assert expected in lines, result.stdout + result.stderr


def test_the_rest_deb_is_tested_and_the_result_recorded(work):
    run = packaged(work)
    done = work.servemi("package", "test", run / "dist" / "servemi-model-shout-rest_1.0.0_amd64.deb")
    assert done.returncode == 0, done.stdout + done.stderr
    assert (
        "servemi-model-shout-rest_1.0.0_amd64.deb: passed" in done.stdout
        and "passed example-1" in done.stdout
    )
    assert "status: passed" in (run / "test-result.yaml").read_text()
