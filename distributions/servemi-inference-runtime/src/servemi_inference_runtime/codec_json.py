"""The JSON codec: the JSON forms of requests and responses (MVP-V-012, MVP-D-057).

This module is the only one that knows the JSON forms. They copy the libraries' own forms, as a
reference that ServeMI implements itself, so the wire format doesn't change with the library
versions in a model's environment (vision D-047):

- a tensor is numpydantic 2.0.1's round-trip form, ``{"type": "numpy", "dtype": "float32",
  "shape": [2, 3], "value": [[…], […]]}``, with ``value`` nested as ``shape`` says (one number when
  the shape is empty);
- a table is Pandera 0.36.0's ``to_format="dict"`` records: one row object, or a list of them for a
  batch;
- everything else is pydantic's own JSON, a float that isn't finite written as the text ``"NaN"``,
  ``"Infinity"`` or ``"-Infinity"``.

The IO classes' field types (``Tensor``, ``Table``, ``Base64Bytes``, ``NonFiniteText``) hand their
JSON values to this module in pydantic's JSON mode, so ``decode`` is ``model_validate_json`` and
``encode`` the model's JSON form; in Python they check in-memory values only.
"""

import datetime as dt
import json
import math
from collections.abc import Mapping, Sequence
from typing import Any, TypeVar

import numpy as np
from pydantic import BaseModel
from pydantic_core import PydanticCustomError

__all__ = [
    "MEDIA_TYPE",
    "NON_FINITE",
    "decode",
    "encode",
    "table_json_schema",
    "table_rows_from_json",
    "table_to_json",
    "tensor_from_json",
    "tensor_json_schema",
    "tensor_to_json",
]

M = TypeVar("M", bound=BaseModel)

MEDIA_TYPE = "application/json"

NON_FINITE = {"NaN": math.nan, "Infinity": math.inf, "-Infinity": -math.inf}

_FLOAT_SCHEMA = {"anyOf": [{"type": "number"}, {"enum": list(NON_FINITE)}]}


def _fail(message: str, subpath: str | None = None) -> PydanticCustomError:
    return PydanticCustomError("json_codec", message, {"subpath": subpath} if subpath else None)


# -- documents ----------------------------------------------------------------------------------


def decode(data: bytes | str, model: type[M]) -> M:
    return model.model_validate_json(data)


def _finite(value: Any) -> Any:
    if isinstance(value, float):
        if math.isnan(value):
            return "NaN"
        if math.isinf(value):
            return "Infinity" if value > 0 else "-Infinity"
        return value
    if isinstance(value, dict):
        return {key: _finite(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_finite(item) for item in value]
    return value


def encode(value: BaseModel) -> bytes:
    document = _finite(value.model_dump(mode="json", by_alias=True))
    return json.dumps(document, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


# -- tensors -----------------------------------------------------------------------------------


def _element_schema(dtype: str) -> dict[str, Any]:
    if dtype == "bool":
        return {"type": "boolean"}
    if dtype.startswith("float"):
        return dict(_FLOAT_SCHEMA)
    info = np.iinfo(np.dtype(dtype))
    return {"type": "integer", "minimum": int(info.min), "maximum": int(info.max)}


def _dimension_schema(dim: Any) -> dict[str, Any]:
    if isinstance(dim, int):
        return {"const": dim, "type": "integer"}
    return {"type": "integer", "minimum": dim.min, "maximum": dim.max}


def _value_schema(dtype: str, dims: Sequence[Any]) -> dict[str, Any]:
    """``value``: nested arrays, one level per dimension, around the elements."""
    schema = _element_schema(dtype)
    for dim in reversed(dims):
        level: dict[str, Any] = {"type": "array", "items": schema}
        if isinstance(dim, int):
            level["minItems"] = level["maxItems"] = dim
        elif dim is None:  # the batch dimension
            level["minItems"] = 1
        else:
            level["minItems"], level["maxItems"] = dim.min, dim.max
        schema = level
    return schema


def tensor_json_schema(
    dtype: str, dims: Sequence[Any], *, batch: bool, description: str | None = None
) -> dict[str, Any]:
    shape = [_dimension_schema(dim) for dim in dims]
    if batch:
        shape.insert(0, {"type": "integer", "minimum": 1})
    if shape:
        shape_schema: dict[str, Any] = {
            "type": "array",
            "prefixItems": shape,
            "minItems": len(shape),
            "maxItems": len(shape),
        }
    else:
        shape_schema = {"type": "array", "maxItems": 0}
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "type": {"const": "numpy", "type": "string"},
            "dtype": {"const": dtype, "type": "string"},
            "shape": shape_schema,
            "value": _value_schema(dtype, ([None] if batch else []) + list(dims)),
        },
        "required": ["type", "dtype", "shape", "value"],
        "additionalProperties": False,
    }
    if description:
        schema["description"] = description
    return schema


def tensor_from_json(value: Any, tensor: Any) -> np.ndarray:
    """The JSON form of a tensor as an array of ``tensor``'s dtype, checked against its shape."""
    if not isinstance(value, Mapping):
        raise _fail('expected an object with "type", "dtype", "shape" and "value"')
    for key in value:
        if key not in ("type", "dtype", "shape", "value"):
            raise _fail(f"unknown key '{key}'", str(key))
    for key in ("type", "dtype", "shape", "value"):
        if key not in value:
            raise _fail("field required", key)
    if value["type"] != "numpy":
        raise _fail(f"expected 'numpy', got {value['type']!r}", "type")
    if value["dtype"] != tensor.dtype:
        raise _fail(f"expected {tensor.dtype}, got {value['dtype']!r}", "dtype")
    shape = value["shape"]
    if not isinstance(shape, list) or not all(
        isinstance(size, int) and not isinstance(size, bool) and size >= 0 for size in shape
    ):
        raise _fail("expected a list of non-negative integers", "shape")
    tensor.check_shape(shape, subpath=True)
    flat: list[Any] = []
    _collect(value["value"], shape, "value", tensor.dtype, flat)
    return np.array(flat, dtype=tensor.np_dtype).reshape(shape)


def _collect(value: Any, shape: Sequence[int], where: str, dtype: str, out: list[Any]) -> None:
    if not shape:
        out.append(_element(value, where, dtype))
        return
    if not isinstance(value, list):
        raise _fail(f"expected a list of {shape[0]} items", where)
    if len(value) != shape[0]:
        raise _fail(f"expected {shape[0]} items, as shape says, got {len(value)}", where)
    for index, item in enumerate(value):
        _collect(item, shape[1:], f"{where}[{index}]", dtype, out)


def _element(item: Any, where: str, dtype: str) -> Any:
    if dtype == "bool":
        if not isinstance(item, bool):
            raise _fail("expected true or false", where)
        return item
    if dtype.startswith("float"):
        if isinstance(item, str):
            if item in NON_FINITE:
                return NON_FINITE[item]
            raise _fail('expected a number, "NaN", "Infinity" or "-Infinity"', where)
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            raise _fail("expected a number", where)
        return float(item)
    if isinstance(item, bool) or not isinstance(item, int):
        raise _fail("expected an integer", where)
    info = np.iinfo(np.dtype(dtype))
    if not info.min <= item <= info.max:
        raise _fail(f"out of range for {dtype} ({info.min} to {info.max})", where)
    return item


def tensor_to_json(array: Any) -> dict[str, Any]:
    array = np.asarray(array)
    return {"type": "numpy", "dtype": str(array.dtype), "shape": list(array.shape), "value": array.tolist()}


# -- tables ------------------------------------------------------------------------------------

_COLUMN_SCHEMAS = {
    "bool": {"type": "boolean"},
    "int": {"type": "integer"},
    "float": _FLOAT_SCHEMA,
    "str": {"type": "string"},
    "datetime": {"type": "string", "format": "date-time"},
    "date": {"type": "string", "format": "date"},
}


def table_json_schema(
    columns: Mapping[str, Mapping[str, Any]], *, batch: bool, description: str | None = None
) -> dict[str, Any]:
    properties: dict[str, Any] = {}
    for name, spec in columns.items():
        item = dict(_COLUMN_SCHEMAS[spec["type"]])
        if spec.get("enum"):
            item["enum"] = list(spec["enum"])
        for key in ("minimum", "maximum"):
            if spec.get(key) is not None:
                item[key] = spec[key]
        if spec.get("nullable"):
            item = {"anyOf": [item, {"type": "null"}]}
        if spec.get("description"):
            item["description"] = spec["description"]
        properties[name] = item
    row = {
        "type": "object",
        "properties": properties,
        "required": list(columns),
        "additionalProperties": False,
    }
    schema: dict[str, Any] = {"type": "array", "items": row, "minItems": 1} if batch else row
    if description:
        schema["description"] = description
    return schema


def table_rows_from_json(
    value: Any, columns: Mapping[str, Mapping[str, Any]], *, batch: bool
) -> list[tuple[str, dict[str, Any]]]:
    """The rows of a table's JSON form, each with where it is (``rows[2]``) and its cells as
    Python values: the text of a non-finite float, a date and time or a date is read here."""
    if batch:
        if not isinstance(value, list):
            raise _fail("expected a list of row objects")
        if not value:
            raise _fail("a batch needs at least 1 row, got 0")
        rows = [(f"rows[{number}]", row) for number, row in enumerate(value)]
    else:
        if not isinstance(value, Mapping):
            raise _fail("expected one row object")
        rows = [("", value)]
    out = []
    for at, row in rows:
        if not isinstance(row, Mapping):
            raise _fail("expected a row object", at or None)
        cells = {}
        for name, cell in row.items():
            where = f"{at}.{name}" if at else str(name)
            spec = columns.get(name)
            cells[name] = _cell_from_json(cell, spec["type"], where) if spec else cell
        out.append((at, cells))
    return out


def _cell_from_json(cell: Any, kind: str, where: str) -> Any:
    if cell is None:
        return None
    if kind == "float" and isinstance(cell, str):
        if cell not in NON_FINITE:
            raise _fail('expected a number, "NaN", "Infinity" or "-Infinity"', where)
        return NON_FINITE[cell]
    if kind == "datetime":
        if not isinstance(cell, str):
            raise _fail("expected an ISO 8601 date and time with an offset", where)
        try:
            return dt.datetime.fromisoformat(cell)
        except ValueError:
            raise _fail("expected an ISO 8601 date and time with an offset", where) from None
    if kind == "date":
        if not isinstance(cell, str):
            raise _fail("expected an ISO 8601 date", where)
        try:
            return dt.date.fromisoformat(cell)
        except ValueError:
            raise _fail("expected an ISO 8601 date", where) from None
    return cell


def table_to_json(rows: list[dict[str, Any]], *, batch: bool) -> Any:
    """Rows of Python values (``Table.rows``) as the JSON form."""
    out = [{name: _cell_to_json(cell) for name, cell in row.items()} for row in rows]
    if batch:
        return out
    if len(out) != 1:
        raise _fail(f"expected one row, got {len(out)}")
    return out[0]


def _cell_to_json(value: Any) -> Any:
    if isinstance(value, dt.datetime):
        return value.isoformat().replace("+00:00", "Z")
    if isinstance(value, dt.date):
        return value.isoformat()
    return value
