# SPDX-License-Identifier: MIT-0
"""The tensor field's wire adapter (MVP-D-015): ``{"dtype", "shape", "data"}`` <-> ``numpy.ndarray``.

``WireTensor`` is the metadata of a generated field, ``Annotated[NDArray[...], WireTensor(...)]``.
It checks the dtype, the rank and each dimension's bounds (naming the dimension), and writes the
array back in the wire form.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from pydantic import GetCoreSchemaHandler, GetJsonSchemaHandler
from pydantic_core import PydanticCustomError, core_schema

from ._wire import NON_FINITE

__all__ = ["Dim", "WireTensor"]


@dataclass(frozen=True)
class Dim:
    """A resizable dimension: its name and its bounds."""

    name: str
    min: int
    max: int


def _fail(message: str, subpath: str | None = None) -> PydanticCustomError:
    return PydanticCustomError("wire_tensor", message, {"subpath": subpath} if subpath else None)


class WireTensor:
    def __init__(
        self, dtype: str, dims: Sequence[int | Dim], *, batch: bool = False, description: str | None = None
    ) -> None:
        self.dtype = dtype
        self.dims = tuple(dims)
        self.batch = batch
        self.description = description
        self.np_dtype = np.dtype(dtype)

    # -- pydantic ----------------------------------------------------------------------------

    def __get_pydantic_core_schema__(self, source: Any, handler: GetCoreSchemaHandler) -> Any:
        return core_schema.no_info_plain_validator_function(
            self.validate,
            serialization=core_schema.plain_serializer_function_ser_schema(self.to_wire, when_used="always"),
        )

    def __get_pydantic_json_schema__(self, schema: Any, handler: GetJsonSchemaHandler) -> dict[str, Any]:
        return self.json_schema()

    def json_schema(self) -> dict[str, Any]:
        shape: list[dict[str, Any]] = []
        if self.batch:
            shape.append({"type": "integer", "minimum": 1})
        for dim in self.dims:
            shape.append(
                {"const": dim, "type": "integer"}
                if isinstance(dim, int)
                else {"type": "integer", "minimum": dim.min, "maximum": dim.max}
            )
        if self.dtype == "bool":
            item: dict[str, Any] = {"type": "boolean"}
        elif self.dtype.startswith("float"):
            item = {"anyOf": [{"type": "number"}, {"enum": list(NON_FINITE)}]}
        else:
            info = np.iinfo(self.np_dtype)
            item = {"type": "integer", "minimum": int(info.min), "maximum": int(info.max)}
        schema: dict[str, Any] = {
            "type": "object",
            "properties": {
                "dtype": {"const": self.dtype, "type": "string"},
                "shape": {
                    "type": "array",
                    "prefixItems": shape,
                    "minItems": len(shape),
                    "maxItems": len(shape),
                },
                "data": {"type": "array", "items": item},
            },
            "required": ["dtype", "shape", "data"],
            "additionalProperties": False,
        }
        if self.description:
            schema["description"] = self.description
        return schema

    # -- validating --------------------------------------------------------------------------

    def validate(self, value: Any) -> np.ndarray:
        if isinstance(value, Mapping):
            array = self._from_wire(value)
        elif isinstance(value, (np.ndarray, list, tuple)):
            array = self._from_memory(value)
        elif isinstance(value, (np.generic, int, float)) and not isinstance(value, bool) and not self.dims:
            array = self._from_memory(np.asarray(value))  # one number is a zero-dimension tensor
        else:
            raise _fail("expected an object with dtype, shape and data, or an array")
        self._check_shape(array.shape, subpath=False)
        return array

    def _from_memory(self, value: Any) -> np.ndarray:
        array = np.asarray(value)
        if array.dtype != self.np_dtype:
            if not np.can_cast(array.dtype, self.np_dtype, casting="safe"):
                raise _fail(f"expected dtype {self.dtype}, got {array.dtype}")
            array = array.astype(self.np_dtype)
        return array

    def _check_shape(self, shape: Sequence[int], *, subpath: bool) -> None:
        def where(index: int) -> str | None:
            return f"shape[{index}]" if subpath else None

        offset = 1 if self.batch else 0
        rank = len(self.dims) + offset
        if len(shape) != rank:
            raise _fail(f"expected {rank} dimensions, got {len(shape)}", "shape" if subpath else None)
        if self.batch and shape[0] < 1:
            raise _fail("a batch needs at least 1 item, got 0", where(0))
        for index, dim in enumerate(self.dims, start=offset):
            size = shape[index]
            if isinstance(dim, int):
                if size != dim:
                    raise _fail(f"expected {dim}, got {size}", where(index))
            elif not dim.min <= size <= dim.max:
                raise _fail(
                    f"dimension '{dim.name}' is {size}, expected {dim.min} to {dim.max}", where(index)
                )

    def _from_wire(self, value: Mapping[str, Any]) -> np.ndarray:
        for key in value:
            if key not in ("dtype", "shape", "data"):
                raise _fail(f"unknown key '{key}'", str(key))
        for key in ("dtype", "shape", "data"):
            if key not in value:
                raise _fail("field required", key)
        if value["dtype"] != self.dtype:
            raise _fail(f"expected {self.dtype}, got {value['dtype']!r}", "dtype")
        shape = value["shape"]
        if not isinstance(shape, list) or not all(
            isinstance(size, int) and not isinstance(size, bool) and size >= 0 for size in shape
        ):
            raise _fail("expected a list of non-negative integers", "shape")
        self._check_shape(shape, subpath=True)
        data = value["data"]
        if not isinstance(data, list):
            raise _fail("expected a flat list of values", "data")
        count = int(np.prod(shape, dtype=np.int64)) if shape else 1
        if len(data) != count:
            raise _fail(f"expected {count} values for shape {shape}, got {len(data)}", "data")
        return np.array([self._element(item, i) for i, item in enumerate(data)], dtype=self.np_dtype).reshape(
            shape
        )

    def _element(self, item: Any, index: int) -> Any:
        where = f"data[{index}]"
        if self.dtype == "bool":
            if not isinstance(item, bool):
                raise _fail("expected true or false", where)
            return item
        if self.dtype.startswith("float"):
            if isinstance(item, str):
                if item in NON_FINITE:
                    return NON_FINITE[item]
                raise _fail('expected a number, "NaN", "Infinity" or "-Infinity"', where)
            if isinstance(item, bool) or not isinstance(item, (int, float)):
                raise _fail("expected a number", where)
            return float(item)
        if isinstance(item, bool) or not isinstance(item, int):
            raise _fail("expected an integer", where)
        info = np.iinfo(self.np_dtype)
        if not info.min <= item <= info.max:
            raise _fail(f"out of range for {self.dtype} ({info.min} to {info.max})", where)
        return item

    # -- serialising -------------------------------------------------------------------------

    def to_wire(self, value: Any) -> dict[str, Any]:
        array = self._from_memory(value)
        return {"dtype": self.dtype, "shape": list(array.shape), "data": array.ravel(order="C").tolist()}
