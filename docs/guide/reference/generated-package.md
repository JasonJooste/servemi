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
from knn_model import KnnModel, Inputs, Params

model = KnnModel.from_env()
outputs = model.predict(Inputs(text="hi"), Params(top_k=2))
print(outputs.echo)
```

`from_env` reads the [settings](settings.md); `predict` takes the generated `Inputs` (and `Params`)
and returns `Outputs`. `predict_batch` takes `InputsBatch` and returns `OutputsBatch`. Every class has
a docstring with the fields, their types and bounds, and a call example (`help(KnnModel.predict)`).
An invalid value is an error before the model runs.

## The command line

A request is a JSON file (`request.json` here holds `{"inputs": {"text": "hi"}, "parameters": {"top_k": 2}}`):

```console
$ python -m knn_model predict --input-json request.json
{"outputs":{"echo":"HIHI"}}
$ python -m knn_model --version
knn-model 1.0.0
...
```

The commands are `predict`, `serve --stdio`, `fetch` and `test`; `--help` lists the exit codes
(0 success, 1 internal error, 2 invalid input, 3 model error, 4 environment error). `predict` writes
one JSON document to standard output; everything the model prints goes to standard error.

```console
$ python -m knn_model test
PASS example-1
```
