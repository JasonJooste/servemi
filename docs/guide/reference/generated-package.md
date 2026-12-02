# The generated package

A generated package is a normal Python package: a command line, a Python API, and the model's files.
It has no dependency on ServeMI. This page uses the model of [Getting started](../index.md).

<!-- invisible-code-block: python
import subprocess, sys
for command in (
    [sys.executable, "-m", "servemi", "import", "python", "./knn", "--config", "knn.yaml"],
    [sys.executable, "-m", "servemi", "package", "specs/knn-model/latest", "--packager", "python"],
):
    done = subprocess.run(command, cwd=root, env=scratch.env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
import glob
source = glob.glob(str(root / "packages/knn-model/python/*/src/src"))[0]
scratch.env["PYTHONPATH"] = source
sys.path.insert(0, source)
(root / "request.json").write_text('{"inputs": {"text": "hi"}, "parameters": {"top_k": 2}}')
-->

## The Python API

```python
from servemi_model_knn_model import Inputs, Model, Params

model = Model.from_env()
outputs = model.predict(Inputs(text="hi"), Params(top_k=2))
print(outputs.echo)
```

Every generated package has the same names: `Model`, its `Config`, and the IO classes `Inputs`,
`InputsBatch`, `Params`, `Outputs` and `OutputsBatch`; the package name says which model it is (`servemi-model-` and the name in the package config)
(`import servemi_model_knn_model as knn` keeps two models apart). `from_env` reads the [config](config.md);
`predict` takes the generated `Inputs` (and `Params`) and returns `Outputs`. `predict_batch` takes
`InputsBatch` and returns `OutputsBatch`. Every class has a docstring with the fields, their types
and bounds; `Model`, `predict` and `predict_batch` also have a call example (`help(Model.predict)`). The classes
hold Python values: a tensor is a numpy array, a table a pandas data frame (one row for a single
item), the rest plain Python values, checked strictly; the spec's `io.casting` says what is cast
(see [the spec](spec.md)). `Inputs.model_validate_json(text)` reads the
[wire format](wire-format.md), and `outputs.model_dump_json()` writes it. An invalid value is an
error before the model runs.

The package's `__init__.py` shows what `Model` does: `__init__` checks the artifacts and calls the
steps module's `load`, and `predict` calls `preprocess`, the model and `postprocess`; its `cli.py`
holds the command line, written with `argparse`. Both call `servemi_inference_runtime` by name for
the parts that are the same in every package.

## The command line

A request is a JSON file (`request.json` here holds `{"inputs": {"text": "hi"}, "parameters": {"top_k": 2}}`):

```console
$ python -m servemi_model_knn_model predict --input-json request.json
{"outputs":{"echo":"HIHI"}}
$ python -m servemi_model_knn_model --version
servemi-model-knn-model 1.0.0
...
```

The commands are `predict`, `serve --stdio`, `fetch` and `test`; `--help` lists them and the
config flags, which go before or after the command. The exit codes are 0 success, 1 internal
error, 2 invalid input or usage, 3 model error and 4 environment error. `predict` writes
one JSON document to standard output; everything the model prints goes to standard error.

```console
$ python -m servemi_model_knn_model test
PASS example-1
```
