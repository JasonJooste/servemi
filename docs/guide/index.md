# Getting started

ServeMI turns a model into a package you can install and call. You describe the model once, in a
**spec**; ServeMI checks it, locks its dependencies and generates the package. This page imports a
small Python model, packages it and tests the package.

## Install

```text
uv tool install servemi
```

installs the command line with the pure-Python importer. The other parts are separate
distributions with the same version: `servemi-import-mlflow`, `servemi-package-python`,
`servemi-package-deb`, `servemi-package-rest`, `servemi-inference-runtime` and `servemi-archive`.

## A model

The model is a class with a `predict` method; its annotations give the spec its inputs, parameters
and outputs.

```python title="knn/knn.py"
from pydantic import BaseModel


class Reply(BaseModel):
    echo: str


class Params(BaseModel):
    top_k: int = 1


class Knn:
    def predict(self, text: str, parameters: Params) -> Reply:
        return Reply(echo=text.upper() * parameters.top_k)
```

Its description, authors, licence and one example are in a config file, because ServeMI never guesses
them:

```yaml title="knn.yaml"
metadata:
  name: knn-model
  version: 1.0.0
  description: Shouts the text it is given.
  authors: [{name: Ada}]
  license: MIT
  source: https://example.org/knn
environment:
  python: ">=3.11"
  dependencies: []
artifacts: {}
examples:
  - request: {inputs: {text: hi}, parameters: {}}
    response: {outputs: {echo: HI}}
```

## Import

```console
$ servemi import python ./knn --config knn.yaml
INFO: ...
imported knn-model into specs/knn-model/...
suggested config: specs/knn-model/.../suggested-config.yaml (0 suggestions)
```

The result is a spec workspace: `specs/knn-model/latest/`. `servemi spec validate` checks it again at
any time, and every later command refuses a spec whose data or code changed since the import.

```console
$ servemi spec validate specs/knn-model/latest/spec.yaml
specs/knn-model/latest/spec.yaml: valid
```

## Package

```console
$ servemi package specs/knn-model/latest --packager python
INFO: lock: resolving pylock.toml
...
packaged knn-model (python) into packages/knn-model/python/...
  packages/knn-model/python/.../dist/servemi_model_knn_model-1.0.0-py3-none-any.whl
```

A package run holds the lock, the generated source and `dist/`. The `deb` packager adds a Debian
package and `rest` a REST server (see [the packagers](reference/packagers.md)).

## Test

`servemi-spec` and `servemi-inference-runtime` are on no index yet. While ServeMI is installed from a checkout, `servemi package` builds their wheels from it into `<cache_dir>/local-wheels/` and locks against those, so packaging and `servemi package test` need no setup. A change to their sources makes the next `servemi package` resolve a new lock. This is a stopgap until they are published. To use wheels of your own instead, point `UV_FIND_LINKS` at their directory (`uv build --wheel --out-dir <dir> distributions/servemi-spec distributions/servemi-inference-runtime`); it then wins.

`servemi package test` installs the wheel into a clean environment from the lock, runs the spec's
examples through it and records the result next to the package.

```console
$ servemi package test packages/knn-model/python/latest/dist/servemi_model_knn_model-1.0.0-py3-none-any.whl
servemi_model_knn_model-1.0.0-py3-none-any.whl: passed
  passed example-1
```

## Publish

`servemi-archive publish` adds tested distributables to a local archive: a package index for wheels, an
apt repository for debs and a mirror of the model's artifacts. It refuses a file without a passing
test result.

```console
$ servemi-archive publish packages/knn-model/python/latest/dist/servemi_model_knn_model-1.0.0-py3-none-any.whl --archive archive
published servemi_model_knn_model-1.0.0-py3-none-any.whl (0 artifact(s) mirrored, 0 already there)
$ servemi-archive serve --archive archive
wrote ...compose.yaml
start it with: docker compose -f ...compose.yaml up -d
```

## All in one

`servemi import-and-package` runs the import, the packaging and the test of every distributable, and
exits with the first non-zero code:

```console
$ servemi import-and-package python ./knn --config knn.yaml --packager python
...
packaged knn-model (python) into packages/knn-model/python/...
  packages/knn-model/python/.../dist/servemi_model_knn_model-1.0.0-py3-none-any.whl
servemi_model_knn_model-1.0.0-py3-none-any.whl: passed
  passed example-1
```

## Next

- [The spec](reference/spec.md), the one document everything is generated from.
- [The wire format](reference/wire-format.md) every interface speaks.
- [The generated package](reference/generated-package.md): its command line and Python API.
- [Config](reference/config.md), [`servemi import`](reference/import.md) and
  [field flags](reference/flags.md).
- [Security](security.md): when your code runs.
