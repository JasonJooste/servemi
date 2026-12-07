"""A suggested example request for a spec whose IO is complete and that has no examples (MVP-D-044).

The values are made up: zero-filled tensors at each dimension's minimum, and the smallest value a
python input's schema allows. The tensors are `.npy` files written into the failed import's workspace
(``examples/``), so the suggestion is a complete `{file, sha256}` reference; nothing is applied until
the suggested config is passed back.
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
from typing import Any

__all__ = ["suggest_examples"]

# dtype -> (the `.npy` descr, bytes per element)
_NPY = {
    "bool": ("|b1", 1),
    "uint8": ("|u1", 1),
    "int8": ("|i1", 1),
    "int16": ("<i2", 2),
    "int32": ("<i4", 4),
    "int64": ("<i8", 8),
    "float16": ("<f2", 2),
    "float32": ("<f4", 4),
    "float64": ("<f8", 8),
}


# the keywords of a python input's schema that `minimal_value` can meet; any other is a constraint it can't
_SIMPLE = {
    "type",
    "enum",
    "const",
    "minimum",
    "exclusiveMinimum",
    "minLength",
    "title",
    "description",
    "default",
}


def npy_zeros(dtype: str, shape: tuple[int, ...]) -> bytes:
    """A version 1.0 `.npy` file of zeros."""
    descr, size = _NPY[dtype]
    dims = "(" + ", ".join(str(n) for n in shape) + ("," if len(shape) == 1 else "") + ")"
    header = f"{{'descr': '{descr}', 'fortran_order': False, 'shape': {dims}, }}"
    padding = -(10 + len(header) + 1) % 64
    header = header + " " * padding + "\n"
    return (
        b"\x93NUMPY\x01\x00"
        + len(header).to_bytes(2, "little")
        + header.encode("latin-1")
        + bytes(math.prod(shape) * size)
    )


def minimal_value(schema: Any) -> tuple[bool, Any]:
    """The smallest value a JSON schema of a python input allows, when it can be told simply."""
    if not isinstance(schema, dict) or not set(schema) <= _SIMPLE:
        return False, None
    if "const" in schema:
        return True, schema["const"]
    if isinstance(schema.get("enum"), list) and schema["enum"]:
        return True, schema["enum"][0]
    kind = schema.get("type")
    if kind == "string":
        return True, "x" * int(schema.get("minLength", 0))
    if kind == "integer":
        return True, int(
            schema.get(
                "minimum", schema.get("exclusiveMinimum", -1) + 1 if "exclusiveMinimum" in schema else 0
            )
        )
    if kind == "number":
        return True, schema.get(
            "minimum", schema["exclusiveMinimum"] + 1 if "exclusiveMinimum" in schema else 0.0
        )
    if kind == "boolean":
        return True, False
    if kind == "array" and not schema.get("minItems"):
        return True, []
    if kind == "object" and not schema.get("required"):
        return True, {}
    return False, None


def _dimension(dim: Any) -> int | None:
    if isinstance(dim, int) and not isinstance(dim, bool):
        return dim
    if isinstance(dim, dict) and isinstance(dim.get("min"), int):
        return dim["min"]
    return None


def suggest_examples(io: Any, workspace: Path) -> list[dict[str, Any]] | None:
    """One example request for ``io`` (the merged spec's ``io``), with its tensor files written into
    ``workspace/examples``; None when the IO isn't complete or has a kind (a table, a python value
    with a constrained schema, a parameter without a default) that can't be made up simply."""
    if not isinstance(io, dict) or not isinstance(io.get("inputs"), dict) or not io["inputs"]:
        return None
    parameters = io.get("parameters") or {}
    if not isinstance(parameters, dict) or any(
        not isinstance(p, dict) or "default" not in p for p in parameters.values()
    ):
        return None
    inputs: dict[str, Any] = {}
    files: dict[str, bytes] = {}
    for name, field in io["inputs"].items():
        kind = field.get("kind") if isinstance(field, dict) else None
        if kind == "tensor":
            shape = [_dimension(d) for d in field.get("shape", [])]
            if field.get("dtype") not in _NPY or any(n is None for n in shape):
                return None
            data = npy_zeros(field["dtype"], tuple(n for n in shape if n is not None))
            files[f"{name}.npy"] = data
            inputs[name] = {"file": f"examples/{name}.npy", "sha256": hashlib.sha256(data).hexdigest()}
        elif kind == "python":
            ok, value = minimal_value(field.get("schema"))
            if not ok:
                return None
            inputs[name] = value
        else:
            return None
    directory = workspace / "examples"
    directory.mkdir(exist_ok=True)
    for file_name, data in files.items():
        (directory / file_name).write_bytes(data)
        inputs_by_file = {
            n: v
            for n, v in inputs.items()
            if isinstance(v, dict) and v.get("file") == f"examples/{file_name}"
        }
        for value in inputs_by_file.values():
            value["file"] = str((directory / file_name).resolve())
    return [{"request": {"inputs": inputs, "parameters": {}}}]
