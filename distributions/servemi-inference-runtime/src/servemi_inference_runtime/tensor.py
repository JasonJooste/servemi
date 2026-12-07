"""The tensor field type of the generated IO classes (MVP-D-015, MVP-D-057).

``Tensor`` is the metadata of a generated field, ``Annotated[np.ndarray, Tensor(...)]``. In Python it
checks an in-memory value: the dtype under the spec's casting rule (``io.casting``), the rank and
each dimension's bounds, naming the dimension. Its JSON form belongs to the JSON codec
(:mod:`.codec_json`), which pydantic's JSON mode calls; the Python API never sees it.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
from pydantic import GetCoreSchemaHandler, GetJsonSchemaHandler
from pydantic_core import PydanticCustomError, core_schema

from . import codec_json

__all__ = ["Dim", "Tensor"]

Casting = Literal["safe", "exact"]


@dataclass(frozen=True)
class Dim:
    """A resizable dimension: its name and its bounds."""

    name: str
    min: int
    max: int


def fail(message: str, subpath: str | None = None) -> PydanticCustomError:
    return PydanticCustomError("tensor", message, {"subpath": subpath} if subpath else None)


class Tensor:
    """A tensor of one dtype and shape, after the batch dimension when ``batch`` is true."""

    def __init__(
        self,
        dtype: str,
        dims: Sequence[int | Dim],
        *,
        batch: bool = False,
        casting: Casting = "safe",
        description: str | None = None,
    ) -> None:
        self.dtype = dtype
        self.dims = tuple(dims)
        self.batch = batch
        self.casting = casting
        self.description = description
        self.np_dtype = np.dtype(dtype)

    # -- pydantic ----------------------------------------------------------------------------

    def __get_pydantic_core_schema__(self, source: Any, handler: GetCoreSchemaHandler) -> Any:
        return core_schema.json_or_python_schema(
            json_schema=core_schema.no_info_plain_validator_function(self.from_json),
            python_schema=core_schema.no_info_plain_validator_function(self.validate),
            serialization=core_schema.plain_serializer_function_ser_schema(
                codec_json.tensor_to_json, when_used="json"
            ),
        )

    def __get_pydantic_json_schema__(self, schema: Any, handler: GetJsonSchemaHandler) -> dict[str, Any]:
        return codec_json.tensor_json_schema(
            self.dtype, self.dims, batch=self.batch, description=self.description
        )

    # -- validating --------------------------------------------------------------------------

    def validate(self, value: Any) -> np.ndarray:
        """An in-memory value: the dtype by the casting rule, then the shape."""
        array = self._exact(value) if self.casting == "exact" else self._safe(value)
        self.check_shape(array.shape)
        return array

    def from_json(self, value: Any) -> np.ndarray:
        """The JSON form, read by the codec; its dtype is the declared one, so nothing is cast."""
        return codec_json.tensor_from_json(value, self)

    def _exact(self, value: Any) -> np.ndarray:
        if isinstance(value, np.generic) and not self.dims:
            value = np.asarray(value)  # a numpy scalar is a zero-dimension tensor
        if not isinstance(value, np.ndarray):
            raise fail(f"expected a numpy array, got {type(value).__name__} (io.casting is exact)")
        if value.dtype != self.np_dtype:
            raise fail(f"expected dtype {self.dtype}, got {value.dtype} (io.casting is exact)")
        return value

    def _safe(self, value: Any) -> np.ndarray:
        if isinstance(value, (np.ndarray, np.generic, list, tuple)):
            array = np.asarray(value)
        elif isinstance(value, (int, float, bool)) and not self.dims:
            array = np.asarray(value)  # one number is a zero-dimension tensor
        else:
            raise fail(f"expected an array, got {type(value).__name__}")
        if array.dtype != self.np_dtype:
            if array.dtype == np.bool_:  # a bool is never a number, as in the spec's JSON Schema (MVP-D-057)
                raise fail(f"expected dtype {self.dtype}, got bool, which is never cast to a number")
            if not np.can_cast(array.dtype, self.np_dtype, casting="safe"):
                raise fail(f"expected dtype {self.dtype}, got {array.dtype}, which can't be cast safely")
            array = array.astype(self.np_dtype)
        return array

    def check_shape(self, shape: Sequence[int], *, subpath: bool = False) -> None:
        def where(index: int) -> str | None:
            return f"shape[{index}]" if subpath else None

        offset = 1 if self.batch else 0
        rank = len(self.dims) + offset
        if len(shape) != rank:
            raise fail(f"expected {rank} dimensions, got {len(shape)}", "shape" if subpath else None)
        if self.batch and shape[0] < 1:
            raise fail("a batch needs at least 1 item, got 0", where(0))
        for index, dim in enumerate(self.dims, start=offset):
            size = shape[index]
            if isinstance(dim, int):
                if size != dim:
                    raise fail(f"expected {dim}, got {size}", where(index))
            elif not dim.min <= size <= dim.max:
                raise fail(f"dimension '{dim.name}' is {size}, expected {dim.min} to {dim.max}", where(index))
