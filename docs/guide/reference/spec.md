# The spec

A spec is one YAML file, `spec.yaml`, that says everything needed to package a model: what it is, what
it runs on, which files it needs, what goes in and out, and how to check it. `servemi import` writes
it; you steer the result with config files and [field flags](flags.md), never by editing it (an
edited spec fails its integrity check).

| Key | Holds |
|-----|-------|
| `servemi_spec` | the spec version, `"0"` while ServeMI is 0.x |
| `metadata` | name, version, description, authors, licence, source, citation, tags |
| `environment` | the Python range, the dependencies, the accelerator index, the device classes |
| `artifacts` | the files the model needs: where they come from and their checksums |
| `model` | the code directory, the entry class, the steps module, the inference arguments |
| `$defs` | the records (JSON Schema objects) the python-kind fields refer to |
| `io` | `batched`, `casting`, and the `inputs`, `parameters` and `outputs` |
| `examples` | requests, the responses expected and the tolerance of the comparison |
| `integrity` | the checksums of the spec and of the code, written by ServeMI |

## An example

This is the smallest valid spec: one integer in, one integer out. (`integrity` is left out; ServeMI
adds it.)

```{.yaml .spec}
servemi_spec: "0"
metadata:
  name: m
  version: "1"
  description: The smallest valid spec.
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
    x:
      kind: python
      schema:
        type: integer
  parameters: {}
  outputs:
    y:
      kind: python
      schema:
        type: integer
examples:
  - name: first
    request:
      inputs: {x: 1}
      parameters: {}
    response:
      outputs: {y: 1}
    tolerance: {atol: 0, rtol: 0}
```

## Fields of `io`

Every input and output has a `kind`:

- `python`: a JSON Schema (a subset: types, bounds, `enum`, `$ref` to a `$defs` record, optional values),
  checked by pydantic.
- `tensor`: a numpy array with a `dtype` (`bool`, `uint8`, `int8`, `int16`, `int32`, `int64`,
  `float16`, `float32`, `float64`) and a `shape`. A dimension is an integer, or `{name, min, max}`
  for one that varies.
- `table`: a pandas data frame with named `columns`, each with a `type` (`bool`, `int`, `float`,
  `str`, `datetime`, `date`), `nullable`, optional `minimum`, `maximum` or `enum`.

`parameters` are values that apply to a whole call and differ from call to call; one without a `default` must be given in every call. `batched` says
whether the model takes whole batches (`true`) or one item at a time. `casting` says what the package
does with a value that isn't exactly the declared form, for inputs and outputs: `safe` (the default)
turns a list into an array and casts an array or a table column to the declared dtype where numpy
calls it safe (`int16` to `float32` is, `float64` to `float32` isn't, so under `safe` a plain list of Python floats is refused for a `float32` field: give an array of the right dtype, or declare `float64`); `exact` casts nothing, so a
tensor must be a numpy array of the declared dtype. Python values are never converted (`"1"` is not
an integer).

## Checking and exporting

`servemi spec validate <spec.yaml>` checks a spec and its files. The spec's request and response
schemas are exported as JSON Schema by `servemi_spec.export_json_schema(spec, form="single")` (or
`"batch"`), and the generated REST server's OpenAPI document carries the same schemas.
