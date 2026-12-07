# The wire format

Every text interface of a generated package speaks one format, version `"1"`: the command line
(`predict --input-json`), serve sessions, the examples `test` reads and the REST server. A request
and its response are JSON documents. The Python API doesn't use it: its classes take and return
numpy arrays, pandas data frames and Python values. The forms copy the libraries' own JSON as a
reference, written by ServeMI's codec so they don't change with library versions: numpydantic's
round-trip form for tensors, Pandera's records for tables, pydantic's JSON for the rest. This page
uses the spec below.

```{.yaml .spec}
servemi_spec: "0"
metadata:
  name: scorer
  version: "1"
  description: Scores a vector and says what it found.
  authors:
    - name: A
      email: null
  license: MIT
  source: local
  citation: null
  tags: []
environment:
  name: null
  python: ">=3.11"
  dependencies: []
  index: null
  devices: [cpu]
  system:
    apt: []
    conda: []
artifacts: {}
model:
  code:
    dir: code
    entry: null
    steps: _servemi_steps
  inference_args: {}
$defs: {}
io:
  batched: false
  casting: safe
  inputs:
    features:
      kind: tensor
      dtype: float32
      shape: [{name: n, min: 1, max: 8}, 2]
    label:
      kind: python
      schema:
        type: string
  parameters:
    top_k:
      type: integer
      minimum: 1
      default: 1
  outputs:
    scores:
      kind: tensor
      dtype: float32
      shape: [{name: n, min: 1, max: 8}]
    note:
      kind: python
      schema:
        type: string
examples:
  - name: first
    request:
      inputs:
        features: {type: numpy, dtype: float32, shape: [1, 2], value: [[1.0, 2.0]]}
        label: a
      parameters: {}
    response:
      outputs:
        scores: {type: numpy, dtype: float32, shape: [1], value: [0.5]}
        note: ok
    tolerance: {atol: 0.001, rtol: 0.001}
```

## One item

A request has `inputs` and `parameters` (and may state `wire_format`). A tensor is
`{"type": "numpy", "dtype", "shape", "value"}` with `value` nested as `shape` says (a single number
when the shape is empty); a python-kind value is its JSON value.

```{.json .wire-request}
{
  "wire_format": "1",
  "inputs": {
    "features": {"type": "numpy", "dtype": "float32", "shape": [2, 2], "value": [[1.0, 2.0], [3.0, 4.0]]},
    "label": "a"
  },
  "parameters": {"top_k": 2}
}
```

The response has the `outputs`:

```{.json .wire-response}
{
  "outputs": {
    "scores": {"type": "numpy", "dtype": "float32", "shape": [2], "value": [0.25, 0.75]},
    "note": "ok"
  }
}
```

## A batch

A batch request has the same shape with every field one dimension longer: the batch size `n` comes
first. A python-kind field is a list with one value per item.

```{.json .wire-batch-request}
{
  "inputs": {
    "features": {"type": "numpy", "dtype": "float32", "shape": [2, 1, 2], "value": [[[1.0, 2.0]], [[3.0, 4.0]]]},
    "label": ["a", "b"]
  },
  "parameters": {"top_k": 2}
}
```

```{.json .wire-batch-response}
{
  "outputs": {
    "scores": {"type": "numpy", "dtype": "float32", "shape": [2, 1], "value": [[0.25], [0.75]]},
    "note": ["ok", "ok"]
  }
}
```

A table is a list of row objects, `[{"column": value, …}, …]`, and bytes are base64 strings.

## Errors

A request that is not valid never reaches the model. The answer is an error document, with the code,
a message and one entry per failing field:

```{.json .wire-error}
{
  "error": {
    "code": "invalid_input",
    "message": "invalid request: inputs.features.shape[1]: expected 2, got 3",
    "errors": [{"path": "inputs.features.shape[1]", "message": "expected 2, got 3"}]
  }
}
```

| Code | Command-line exit code | REST status | Meaning |
|------|------------------------|-------------|---------|
| `invalid_input` | 2 | 422 | the request does not match the spec |
| `model_error` | 3 | 500 | the model raised |
| `environment_error` | 4 | 503 | an artifact is missing, the network is down, the session ended |
| `internal_error` | 1 | 500 | a bug in the generated package |

## Serve sessions

`<package> serve --stdio` talks over stdin and stdout in frames, `<type> application/json <length>`,
a newline, then `length` bytes. It sends `ready` (with the package, its version and its metadata),
then answers each `predict` or `predict_batch` frame with a `result` or an `error` frame, in order. It
exits 0 when stdin closes.
