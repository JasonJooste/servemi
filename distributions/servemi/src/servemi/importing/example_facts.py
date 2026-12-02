"""What an example value shows about its field (R-FUNC-IMP-004, vision D-020).

Names, kinds, dtypes and ranks are facts; bounds and the types of python values are suggestions. Files
are read for their headers only: ``.npy`` and ``.safetensors`` carry dtype and shape up front, so no
array library is needed, and nothing in the user's code runs.
"""

from __future__ import annotations

import ast
import json
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from servemi_spec.models import is_file_ref

__all__ = ["Fact", "PythonFact", "TensorFact", "Unreadable", "observe", "schema_from_value"]

_NPY_DTYPES = {
    "b1": "bool",
    "u1": "uint8",
    "i1": "int8",
    "i2": "int16",
    "i4": "int32",
    "i8": "int64",
    "f2": "float16",
    "f4": "float32",
    "f8": "float64",
}
_SAFETENSORS_DTYPES = {
    "BOOL": "bool",
    "U8": "uint8",
    "I8": "int8",
    "I16": "int16",
    "I32": "int32",
    "I64": "int64",
    "F16": "float16",
    "F32": "float32",
    "F64": "float64",
}


@dataclass(frozen=True)
class TensorFact:
    dtype: str
    shape: tuple[int, ...]
    where: str  # how it was read, for messages: "examples/a.npy", "an inline value"


@dataclass(frozen=True)
class PythonFact:
    value: Any
    where: str


@dataclass(frozen=True)
class Unreadable:
    reason: str


Fact = TensorFact | PythonFact | Unreadable


def _npy(path: Path) -> TensorFact | Unreadable:
    with path.open("rb") as stream:
        if stream.read(6) != b"\x93NUMPY":
            return Unreadable(f"{path.name} is not a .npy file")
        major = stream.read(2)[0]
        length = struct.unpack("<H" if major == 1 else "<I", stream.read(2 if major == 1 else 4))[0]
        header = stream.read(length).decode("latin1")
    try:
        meta = ast.literal_eval(header)
        descr, shape = str(meta["descr"]), tuple(int(n) for n in meta["shape"])
    except (ValueError, SyntaxError, KeyError, TypeError):
        return Unreadable(f"{path.name} has an unreadable .npy header")
    dtype = _NPY_DTYPES.get(descr[1:] if descr[:1] in "<>|=" else descr)
    if dtype is None:
        return Unreadable(f"{path.name} has dtype {descr!r}, which is not a ServeMI tensor dtype")
    return TensorFact(dtype, shape, f"examples file {path.name}")


def _safetensors(path: Path) -> TensorFact | Unreadable:
    with path.open("rb") as stream:
        (length,) = struct.unpack("<Q", stream.read(8))
        try:
            header = json.loads(stream.read(length))
        except (ValueError, UnicodeDecodeError):
            return Unreadable(f"{path.name} has an unreadable safetensors header")
    tensors = {k: v for k, v in header.items() if k != "__metadata__"}
    if len(tensors) != 1:
        return Unreadable(f"{path.name} holds {len(tensors)} tensors (expected exactly one per input)")
    (entry,) = tensors.values()
    dtype = _SAFETENSORS_DTYPES.get(entry.get("dtype"))
    if dtype is None:
        return Unreadable(
            f"{path.name} has dtype {entry.get('dtype')!r}, which is not a ServeMI tensor dtype"
        )
    return TensorFact(dtype, tuple(entry["shape"]), f"examples file {path.name}")


def schema_from_value(value: Any) -> dict[str, Any]:
    """A python-kind schema that fits ``value`` (a suggestion: generalisations are a person's call)."""
    if value is None:
        return {"type": "null"}
    if isinstance(value, bool):
        return {"type": "boolean"}
    if isinstance(value, int):
        return {"type": "integer"}
    if isinstance(value, float):
        return {"type": "number"}
    if isinstance(value, str):
        return {"type": "string"}
    if isinstance(value, list):
        members: list[dict[str, Any]] = []
        for item in value:
            schema = schema_from_value(item)
            if schema not in members:
                members.append(schema)
        if not members:
            return {"type": "array", "items": {"type": "string"}}
        return {"type": "array", "items": members[0] if len(members) == 1 else {"anyOf": members}}
    if isinstance(value, dict):
        members = []
        for item in value.values():
            schema = schema_from_value(item)
            if schema not in members:
                members.append(schema)
        if not members:
            return {"type": "object", "additionalProperties": {"type": "string"}}
        return {
            "type": "object",
            "additionalProperties": members[0] if len(members) == 1 else {"anyOf": members},
        }
    return {"type": "string"}


def observe(value: Any, root: Path) -> Fact:
    """What one example value (inline or a ``{file, sha256}`` reference) shows."""
    if is_file_ref(value) or (isinstance(value, dict) and set(value) == {"file"}):
        name = str(value["file"])
        path = root / name
        if not path.is_file():
            return Unreadable(f"{name} is not in {root}")
        suffix = path.suffix.lower()
        if suffix == ".npy":
            return _npy(path)
        if suffix == ".safetensors":
            return _safetensors(path)
        if suffix == ".json":
            try:
                return PythonFact(json.loads(path.read_text(encoding="utf-8")), f"examples file {name}")
            except ValueError:
                return Unreadable(f"{name} is not valid JSON")
        return Unreadable(
            f"{name}: reading a {suffix} example needs a table library; state the field in a config file"
        )
    if (
        isinstance(value, dict)
        and set(value) == {"type", "dtype", "shape", "value"}
        and value["type"] == "numpy"
    ):
        try:
            return TensorFact(
                str(value["dtype"]), tuple(int(n) for n in value["shape"]), "an inline example value"
            )
        except (TypeError, ValueError):
            return Unreadable("an inline tensor with a shape that isn't a list of integers")
    return PythonFact(value, "an inline example value")
