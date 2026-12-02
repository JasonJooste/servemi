"""JSON Schema (draft 2020-12) of a spec's requests and responses (R-FUNC-SPEC-017, MVP-V-012).

The export describes exactly the wire documents of MVP-V-012, in both forms, so that REST's
OpenAPI document, the generated pydantic models and this export agree. It is built from the spec
directly, not through pydantic.

A tensor is numpydantic 2.0.1's round-trip form, ``{"type": "numpy", "dtype", "shape", "value"}``
with ``value`` nested as ``shape`` says (MVP-D-057). What JSON Schema can't say is left to the
runtime: ``value`` nesting exactly as the ``shape`` it states (:func:`check_tensor_value`), and every
input of a batch having the same batch size.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Literal

if TYPE_CHECKING:  # pragma: no cover
    from servemi_spec.models import IOField, Spec, TensorField

__all__ = ["check_tensor_value", "export_json_schema", "field_schema", "parameter_schema"]

DRAFT = "https://json-schema.org/draft/2020-12/schema"
WIRE_FORMAT = "1"
NON_FINITE = ["NaN", "Infinity", "-Infinity"]

_INT_RANGES = {
    "uint8": (0, 2**8 - 1),
    "int8": (-(2**7), 2**7 - 1),
    "int16": (-(2**15), 2**15 - 1),
    "int32": (-(2**31), 2**31 - 1),
    "int64": (-(2**63), 2**63 - 1),
}


def _float_schema(extra: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """A float on the wire: a JSON number, or one of the strings for non-finite values."""
    return {"anyOf": [{"type": "number", **(extra or {})}, {"enum": list(NON_FINITE)}]}


def _element_schema(dtype: str) -> dict[str, Any]:
    if dtype == "bool":
        return {"type": "boolean"}
    if dtype in _INT_RANGES:
        low, high = _INT_RANGES[dtype]
        return {"type": "integer", "minimum": low, "maximum": high}
    return _float_schema()


def _dimension_schema(dim: Any) -> dict[str, Any]:
    if isinstance(dim, int):
        return {"const": dim, "type": "integer"}
    return {"type": "integer", "minimum": dim.min, "maximum": dim.max}


def _value_schema(dtype: str, dims: list[Any]) -> dict[str, Any]:
    """``value``: nested arrays, one level per dimension (``None`` is the batch's), around the elements."""
    schema = _element_schema(dtype)
    for dim in reversed(dims):
        level: dict[str, Any] = {"type": "array", "items": schema}
        if isinstance(dim, int):
            level["minItems"] = level["maxItems"] = dim
        elif dim is None:
            level["minItems"] = 1
        else:
            level["minItems"], level["maxItems"] = dim.min, dim.max
        schema = level
    return schema


def _tensor_schema(field: TensorField, *, batch: bool) -> dict[str, Any]:
    dims = [_dimension_schema(dim) for dim in field.shape]
    if batch:
        dims.insert(0, {"type": "integer", "minimum": 1})
    if dims:
        shape: dict[str, Any] = {
            "type": "array",
            "prefixItems": dims,
            "minItems": len(dims),
            "maxItems": len(dims),
        }
    else:
        shape = {"type": "array", "maxItems": 0}
    return {
        "type": "object",
        "properties": {
            "type": {"const": "numpy", "type": "string"},
            "dtype": {"const": field.dtype, "type": "string"},
            "shape": shape,
            "value": _value_schema(field.dtype, ([None] if batch else []) + list(field.shape)),
        },
        "required": ["type", "dtype", "shape", "value"],
        "additionalProperties": False,
    }


def _column_schema(column: Any) -> dict[str, Any]:
    kind = column.type
    bounds: dict[str, Any] = {}
    if column.minimum is not None:
        bounds["minimum"] = column.minimum
    if column.maximum is not None:
        bounds["maximum"] = column.maximum
    if kind == "bool":
        schema: dict[str, Any] = {"type": "boolean"}
    elif kind == "int":
        schema = {"type": "integer", **bounds}
    elif kind == "float":
        schema = _float_schema(bounds)
    elif kind == "str":
        schema = {"type": "string"}
        if column.enum is not None:
            schema["enum"] = list(column.enum)
    elif kind == "datetime":
        schema = {"type": "string", "format": "date-time"}
    else:  # date
        schema = {"type": "string", "format": "date"}
    if column.nullable:
        return {"anyOf": [schema, {"type": "null"}]}
    return schema


def _row_schema(field: Any) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": {name: _column_schema(column) for name, column in field.columns.items()},
        "required": list(field.columns),
        "additionalProperties": False,
    }


def field_schema(field: IOField, *, batch: bool) -> dict[str, Any]:
    """The schema of one input or output value, as a single item or as a batch."""
    if field.kind == "tensor":
        return _tensor_schema(field, batch=batch)  # type: ignore[arg-type]
    item = _row_schema(field) if field.kind == "table" else dict(field.schema_)  # type: ignore[union-attr]
    if not batch:
        return item
    # a batch has at least one item, as a tensor's batch dimension does
    return {"type": "array", "items": item, "minItems": 1}


def parameter_schema(schema: Mapping[str, Any]) -> dict[str, Any]:
    """The schema of one parameter's value (parameters are never batched)."""
    return dict(schema)


def check_tensor_value(value: Any, field: TensorField) -> list[str]:
    """Problems of a tensor value that its JSON Schema can't express."""
    if not isinstance(value, Mapping):
        return []
    shape = value.get("shape")
    if not isinstance(shape, list) or "value" not in value:
        return []
    if not all(isinstance(n, int) and not isinstance(n, bool) for n in shape):
        return []
    return _nesting(value["value"], shape, "value")


def _nesting(value: Any, shape: list[int], where: str) -> list[str]:
    """Problems where ``value`` doesn't nest as ``shape`` says."""
    if not shape:
        return [f"{where} is a list but shape says one element"] if isinstance(value, list) else []
    if not isinstance(value, list):
        return [f"{where} is not a list of {shape[0]} items, as shape says"]
    if len(value) != shape[0]:
        return [f"{where} has {len(value)} items but shape says {shape[0]}"]
    return [problem for i, item in enumerate(value) for problem in _nesting(item, shape[1:], f"{where}[{i}]")]


def _with_description(schema: dict[str, Any], description: str | None) -> dict[str, Any]:
    if description is None or "description" in schema:
        return schema
    return {**schema, "description": description}


def export_json_schema(spec: Spec, *, form: Literal["single", "batch"]) -> dict[str, dict[str, Any]]:
    """``{"request": …, "response": …}``, draft 2020-12, for one form."""
    batch = form == "batch"
    inputs = {
        name: _with_description(field_schema(field, batch=batch), field.description)
        for name, field in spec.io.inputs.items()
    }
    outputs = {
        name: _with_description(field_schema(field, batch=batch), field.description)
        for name, field in spec.io.outputs.items()
    }
    parameters = {name: parameter_schema(schema) for name, schema in spec.io.parameters.items()}
    required_parameters = [name for name, schema in spec.io.parameters.items() if "default" not in schema]

    request_properties: dict[str, Any] = {
        "wire_format": {"const": WIRE_FORMAT, "type": "string"},
        "inputs": {
            "type": "object",
            "properties": inputs,
            "required": list(inputs),
            "additionalProperties": False,
        },
        "parameters": {
            "type": "object",
            "properties": parameters,
            "required": required_parameters,
            "additionalProperties": False,
        },
    }
    request: dict[str, Any] = {
        "$schema": DRAFT,
        "type": "object",
        "properties": request_properties,
        "required": ["inputs", *(["parameters"] if required_parameters else [])],
        "additionalProperties": False,
    }
    response: dict[str, Any] = {
        "$schema": DRAFT,
        "type": "object",
        "properties": {
            "outputs": {
                "type": "object",
                "properties": outputs,
                "required": list(outputs),
                "additionalProperties": False,
            }
        },
        "required": ["outputs"],
        "additionalProperties": False,
    }
    if spec.defs:
        request["$defs"] = {name: dict(schema) for name, schema in spec.defs.items()}
        response["$defs"] = {name: dict(schema) for name, schema in spec.defs.items()}
    return {"request": request, "response": response}
