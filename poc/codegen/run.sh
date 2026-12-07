#!/bin/sh
# R-POC-002: a hand-written spec generates, with a throwaway generator, a Python package whose
# code a reader can follow; the package installs in a clean environment and runs its example.
set -eu
cd "$(dirname "$0")"
work="${POC_WORKDIR:-$(mktemp -d)}"
trap '[ -n "${POC_WORKDIR:-}" ] || rm -rf "$work"' EXIT

# The generator's environment (it is not the package's).
uv venv --quiet "$work/generator-env"
uv pip install --quiet --python "$work/generator-env/bin/python" pyyaml jinja2
"$work/generator-env/bin/python" generate.py "$work/package"

# A clean environment with only the generated package and its dependencies.
uv venv --quiet "$work/package-env"
uv pip install --quiet --python "$work/package-env/bin/python" "$work/package"

echo "--- poc-scale test"
"$work/package-env/bin/poc-scale" test
echo "--- poc-scale predict"
"$work/package-env/bin/poc-scale" predict <<'JSON'
{"inputs": {"features": {"dtype": "float32", "shape": [4], "data": [1.0, 3.0, 2.0, 0.5]}}, "parameters": {"factor": 2.0}}
JSON
echo "--- an invalid request is refused before the model runs, naming the field"
if error=$("$work/package-env/bin/poc-scale" predict 2>&1 <<'JSON'
{"inputs": {"features": {"dtype": "float32", "shape": [3], "data": [1.0, 3.0, 2.0]}}}
JSON
); then echo "expected a failure" >&2; exit 1; fi
echo "$error" | grep -q "inputs.features" || { echo "$error" >&2; echo "error doesn't name the field" >&2; exit 1; }
echo "rejected, naming inputs.features"
echo "POC codegen: OK"
