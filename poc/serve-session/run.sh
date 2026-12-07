#!/bin/sh
# R-POC-001: start `serve --stdio` of a hand-written package installed in one uv environment and
# drive it from a client in another, for 1000 requests; close stdin and check exit 0.
set -eu
cd "$(dirname "$0")"
work="${POC_WORKDIR:-$(mktemp -d)}"
trap '[ -n "${POC_WORKDIR:-}" ] || rm -rf "$work"' EXIT

# Environment 1: the model package alone (no client code).
uv venv --quiet "$work/model-env"
uv pip install --quiet --python "$work/model-env/bin/python" ./model

# Environment 2: the client alone (standard library only, no model code).
uv venv --quiet "$work/client-env"

"$work/client-env/bin/python" client/demo.py "$work/model-env/bin/poc-echo" serve --stdio
echo "POC serve-session: OK"
