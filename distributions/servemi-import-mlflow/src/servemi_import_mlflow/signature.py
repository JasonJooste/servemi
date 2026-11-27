"""An MLflow signature read as a spec's IO (MVP-D-011, R-FUNC-IMP-020).

Nothing here imports ``mlflow``: the signature is the JSON strings of ``MLmodel``. pyfunc always takes
batches, so the leading ``-1`` dimension of a tensor is the batch and ``io.batched`` is true.
"""

from __future__ import annotations

import json
import keyword
import re
from dataclasses import dataclass, field
from typing import Any

from servemi_spec.names import SNAKE_NAME

__all__ = ["IoRead", "read_signature"]

TENSOR_DTYPES = {
    "bool", "uint8", "int8", "int16", "int32", "int64", "float16", "float32", "float64",
}  # fmt: skip
#: MLflow's column types: (spec table column type, spec tensor dtype, JSON schema type)
COLUMN_TYPES: dict[str, tuple[str, str | None, str]] = {
    "boolean": ("bool", "bool", "boolean"),
    "integer": ("int", "int32", "integer"),
    "long": ("int", "int64", "integer"),
    "float": ("float", "float32", "number"),
    "double": ("float", "float64", "number"),
    "string": ("str", None, "string"),
    "datetime": ("datetime", None, "string"),
}
PARAMETER_TYPES = {
    "boolean": "boolean",
    "integer": "integer",
    "long": "integer",
    "float": "number",
    "double": "number",
    "string": "string",
}


@dataclass
class IoRead:
    """What the signature gives: spec fields, the gaps it leaves, and what the steps module needs."""

    inputs: dict[str, Any] | None = None
    outputs: dict[str, Any] | None = None
    parameters: dict[str, Any] | None = None
    notes: dict[tuple[str, ...], str] = field(default_factory=dict)
    suggestions: dict[tuple[str | int, ...], Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    inputs_form: str | None = None  # unnamed-tensor | named-tensors | table | unnamed-column
    input_names: dict[str, str] = field(default_factory=dict)  # spec name -> MLflow name (named tensors)
    parameter_names: dict[str, str] = field(default_factory=dict)  # spec name -> MLflow name
    output_names: dict[str, str | None] = field(default_factory=dict)  # spec name -> MLflow column name
    defaults: list[tuple[tuple[str, ...], str]] = field(
        default_factory=list
    )  # (path, reason) of names we chose


def _loads(text: Any, where: str, errors: list[str]) -> list[dict[str, Any]] | None:
    if text is None:
        return None
    try:
        value = json.loads(text) if isinstance(text, str) else text
    except json.JSONDecodeError as error:
        errors.append(f"MLmodel signature.{where}: not JSON ({error})")
        return None
    if not isinstance(value, list):
        errors.append(f"MLmodel signature.{where}: expected a list")
        return None
    return value


def _spec_name(name: str, path: tuple[str, ...], io: IoRead, taken: dict[str, str]) -> str | None:
    """A ServeMI name for an MLflow name (MVP-D-005): a valid one is kept, any other is made valid
    (``input-ids`` -> ``input_ids``) and logged like a default; the steps module maps it back."""
    where = ".".join(path)
    candidate = name
    if not SNAKE_NAME.match(name) or keyword.iskeyword(name):
        candidate = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
        if not SNAKE_NAME.match(candidate) or keyword.iskeyword(candidate):
            io.errors.append(
                f"{where}: the MLflow name {name!r} can't be made a ServeMI name; rename it in the model"
            )
            return None
        io.defaults.append(((*path[:-1], candidate), f"the MLflow name {name!r} isn't a ServeMI name"))
    if taken.get(candidate, name) != name:
        io.errors.append(
            f"{where}: the MLflow names {taken[candidate]!r} and {name!r} both become {candidate!r}"
        )
        return None
    taken[candidate] = name
    return candidate


def _tensor(item: dict[str, Any], path: tuple[str, ...], io: IoRead) -> dict[str, Any] | None:
    spec = item.get("tensor-spec") or {}
    dtype, shape = spec.get("dtype"), spec.get("shape")
    where = ".".join(path)
    if dtype not in TENSOR_DTYPES:
        io.errors.append(
            f"{where}: tensor dtype {dtype!r} has no ServeMI dtype ({', '.join(sorted(TENSOR_DTYPES))})"
        )
        return None
    if not isinstance(shape, list) or not shape or shape[0] != -1:
        io.errors.append(
            f"{where}: the signature's shape {shape} doesn't start with -1; "
            "pyfunc takes batches, so the first dimension is the batch"
        )
        return None
    rest = shape[1:]
    field_: dict[str, Any] = {"kind": "tensor", "dtype": dtype}
    if any(n == -1 for n in rest):
        io.notes[(*path, "shape")] = (
            f"the signature has a free dimension in shape {shape}; give the bounds of each in a config file"
        )
        io.suggestions[(*path, "shape")] = [
            {"name": f"dim{i}", "min": 1, "max": 1} if n == -1 else n for i, n in enumerate(rest)
        ]
    else:
        field_["shape"] = list(rest)
    return field_


def _column(item: dict[str, Any], path: tuple[str, ...], io: IoRead) -> dict[str, Any] | None:
    kind = item.get("type")
    if kind not in COLUMN_TYPES:
        io.errors.append(
            f"{'.'.join(path)}: the column type {kind!r} isn't supported ({', '.join(COLUMN_TYPES)})"
        )
        return None
    return {"type": COLUMN_TYPES[kind][0], "nullable": not item.get("required", True)}


def _side(items: list[dict[str, Any]], side: str, io: IoRead) -> dict[str, Any] | None:
    """The fields of one side (inputs or outputs) of the signature."""
    base = ("io", side)
    tensors = [i for i in items if i.get("type") == "tensor"]
    if tensors and len(tensors) != len(items):
        io.errors.append(f"io.{side}: the signature mixes tensor and column specs")
        return None
    named = [i for i in items if i.get("name")]
    if named and len(named) != len(items):
        io.errors.append(f"io.{side}: the signature has both named and unnamed specs")
        return None
    unnamed = not named
    if unnamed and len(items) != 1:
        io.errors.append(f"io.{side}: the signature has {len(items)} unnamed specs (expected one)")
        return None
    fields: dict[str, Any] = {}
    taken: dict[str, str] = {}
    if tensors:
        for item in items:
            given = item.get("name")
            fallback = "data" if side == "inputs" else "predictions"
            name = _spec_name(given, (*base, given), io, taken) if given else fallback
            if name is None:
                return None
            if side == "outputs":
                io.output_names[name] = given
            elif given:
                io.input_names[name] = given
            made = _tensor(item, (*base, name), io)
            if made is None:
                return None
            fields[name] = made
        if side == "inputs":
            io.inputs_form = "unnamed-tensor" if unnamed else "named-tensors"
        return fields
    if side == "inputs":
        if unnamed:
            kind = items[0].get("type")
            if kind not in COLUMN_TYPES:
                io.errors.append(f"io.inputs.data: the column type {kind!r} isn't supported")
                return None
            fields["data"] = {"kind": "python", "schema": {"type": COLUMN_TYPES[kind][2]}}
            io.inputs_form = "unnamed-column"
            return fields
        columns = {}
        for item in items:
            column = _column(item, (*base, "data", "columns", item["name"]), io)
            if column is None:
                return None
            columns[item["name"]] = column
        io.inputs_form = "table"
        return {"data": {"kind": "table", "columns": columns}}
    # outputs: an unnamed column is a python list; each named column is an output
    if unnamed:
        kind = items[0].get("type")
        if kind not in COLUMN_TYPES:
            io.errors.append(f"io.outputs.predictions: the column type {kind!r} isn't supported")
            return None
        io.output_names["predictions"] = None
        return {"predictions": {"kind": "python", "schema": {"type": COLUMN_TYPES[kind][2]}}}
    columns = {}
    for item in items:
        column = _column(item, (*base, "predictions", "columns", item["name"]), io)
        if column is None:
            return None
        columns[item["name"]] = column
    io.output_names["predictions"] = None
    return {"predictions": {"kind": "table", "columns": columns}}


def _parameters(items: list[dict[str, Any]], io: IoRead) -> dict[str, Any]:
    found: dict[str, Any] = {}
    taken: dict[str, str] = {}
    for item in items:
        given = str(item.get("name"))
        name = _spec_name(given, ("io", "parameters", given), io, taken)
        if name is None:
            continue
        io.parameter_names[name] = given
        kind = PARAMETER_TYPES.get(str(item.get("type")))
        if kind is None:
            io.errors.append(
                f"io.parameters.{given}: the parameter type {item.get('type')!r} isn't supported"
            )
            continue
        schema: dict[str, Any] = {"type": kind}
        if item.get("shape") is not None:
            schema = {"type": "array", "items": schema}
        if "default" in item:
            schema["default"] = item["default"]
        found[name] = schema
    return found


def read_signature(signature: dict[str, Any] | None) -> IoRead:
    io = IoRead()
    if not signature:
        reason = "MLmodel has no signature; state the field in a config file"
        io.notes[("io", "inputs")] = reason
        io.notes[("io", "outputs")] = reason
        return io
    inputs = _loads(signature.get("inputs"), "inputs", io.errors)
    outputs = _loads(signature.get("outputs"), "outputs", io.errors)
    params = _loads(signature.get("params"), "params", io.errors)
    if inputs:
        io.inputs = _side(inputs, "inputs", io)
    else:
        io.notes[("io", "inputs")] = "MLmodel's signature has no inputs; state the field in a config file"
    if outputs:
        io.outputs = _side(outputs, "outputs", io)
    else:
        io.notes[("io", "outputs")] = "MLmodel's signature has no outputs; state the field in a config file"
    io.parameters = _parameters(params or [], io)
    return io
