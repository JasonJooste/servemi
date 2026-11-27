# SPDX-License-Identifier: MIT-0
"""The prediction pipeline (MVP-D-009): decode -> validate -> preprocess -> call -> postprocess -> encode.

The steps module gives ``load``, ``preprocess`` and ``postprocess``; this file does the rest:
batching (a model that isn't batched is called per item; a batched one gets a single item as a
batch of one), the checks that make an invalid request never reach the model, and turning
whatever the model raises into a :class:`ModelFailure`.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import ModuleType
from typing import Any

from pydantic import BaseModel, ValidationError

try:  # only the packages with a tensor field have numpy, and only those with a table pandas
    import numpy as np
except ImportError:  # pragma: no cover
    np = None  # type: ignore[assignment]
try:
    import pandas as pd
except ImportError:  # pragma: no cover
    pd = None  # type: ignore[assignment]

from . import _codec_json as codec
from ._wire import InvalidInput, ModelFailure, WireError, errors_from_validation

__all__ = ["Pipeline", "batch_size", "check_batch_sizes", "run_json", "split_batch", "join_items"]


def _is_array(value: Any) -> bool:
    return np is not None and isinstance(value, np.ndarray)


def _is_frame(value: Any) -> bool:
    return pd is not None and isinstance(value, pd.DataFrame)


def batch_size(value: Any) -> int:
    if _is_array(value):
        return int(value.shape[0])
    return len(value)


def check_batch_sizes(inputs: BaseModel) -> int:
    """The common batch size of every field; fails naming each field's size when they differ."""
    sizes = {name: batch_size(getattr(inputs, name)) for name in type(inputs).model_fields}
    if len(set(sizes.values())) > 1:
        listing = ", ".join(f"{name}: {size}" for name, size in sizes.items())
        raise InvalidInput(
            f"inputs: batch sizes differ ({listing})",
            [{"path": "inputs", "message": f"batch sizes differ ({listing})"}],
        )
    return next(iter(sizes.values()), 0)


def _item(value: Any, index: int) -> Any:
    if _is_array(value):
        return value[index]
    if _is_frame(value):
        return value.iloc[[index]].reset_index(drop=True)
    return value[index]


def split_batch(batch: BaseModel, item_class: type[BaseModel]) -> list[BaseModel]:
    """The items of a batch, each validated as ``item_class``."""
    count = check_batch_sizes(batch) if type(batch).model_fields else 0
    return [
        item_class(**{name: _item(getattr(batch, name), i) for name in type(batch).model_fields})
        for i in range(count)
    ]


def _stack(values: list[Any]) -> Any:
    if values and _is_array(values[0]):
        return np.stack(values)
    if values and _is_frame(values[0]):
        return pd.concat(values, ignore_index=True)
    return list(values)


def join_items(items: list[BaseModel], batch_class: type[BaseModel]) -> BaseModel:
    return batch_class(
        **{name: _stack([getattr(i, name) for i in items]) for name in batch_class.model_fields}
    )


def _single_of_batch(value: Any) -> Any:
    """One item as a batch of one."""
    if _is_array(value):
        return value[np.newaxis]
    if _is_frame(value):
        return value.reset_index(drop=True)
    return [value]


def _first(value: Any) -> Any:
    return _item(value, 0)


class Pipeline:
    """Runs the steps of a model for one wrapper."""

    def __init__(
        self,
        steps: ModuleType,
        model: Any,
        *,
        batched: bool,
        schema: ModuleType,
    ) -> None:
        self.steps = steps
        self.fn = model
        self.batched = batched
        self.schema = schema

    def _run(self, inputs: BaseModel, parameters: BaseModel, outputs_class: type[BaseModel]) -> BaseModel:
        try:
            args, kwargs = self.steps.preprocess(inputs, parameters)
            raw = self.fn(*args, **kwargs)
            mapping = self.steps.postprocess(raw)
        except WireError:
            raise
        except Exception as error:
            raise ModelFailure(f"the model raised {type(error).__name__}: {error}") from error
        try:
            if isinstance(mapping, outputs_class):
                return mapping
            if not isinstance(mapping, Mapping):
                raise ModelFailure(f"postprocess must return a mapping, got {type(mapping).__name__}")
            return outputs_class(**mapping)
        except ValidationError as error:
            errors = errors_from_validation(error, ("outputs",))
            listing = "; ".join(f"{e['path']}: {e['message']}" for e in errors)
            raise ModelFailure(f"the model's output is not valid: {listing}", errors) from None

    def predict(self, inputs: BaseModel, parameters: BaseModel) -> BaseModel:
        schema = self.schema
        if not self.batched:
            return self._run(inputs, parameters, schema.Outputs)
        batch = schema.InputsBatch(
            **{name: _single_of_batch(getattr(inputs, name)) for name in type(inputs).model_fields}
        )
        result = self._run(batch, parameters, schema.OutputsBatch)
        return schema.Outputs(**{name: _first(getattr(result, name)) for name in type(result).model_fields})

    def predict_batch(self, inputs: BaseModel, parameters: BaseModel) -> BaseModel:
        schema = self.schema
        count = check_batch_sizes(inputs) if type(inputs).model_fields else 0
        if count == 0 and type(inputs).model_fields:
            raise InvalidInput("inputs: a batch needs at least 1 item")
        if self.batched:
            return self._run(inputs, parameters, schema.OutputsBatch)
        items = [self._run(item, parameters, schema.Outputs) for item in split_batch(inputs, schema.Inputs)]
        if not items and count == 0:
            raise InvalidInput("inputs: a batch needs at least 1 item")
        return join_items(items, schema.OutputsBatch)


def run_json(wrapper: Any, body: bytes | str, *, batch: bool) -> bytes:
    """A request document to a response document: the one place that turns text into calls on the
    wrapper's ``predict`` or ``predict_batch`` (the CLI, serve sessions and REST all use it)."""
    schema = wrapper.schema
    request_class = schema.BatchRequest if batch else schema.Request
    try:
        request = codec.decode(body, request_class)
    except ValidationError as error:
        errors = errors_from_validation(error)
        detail = "; ".join(f"{e['path']}: {e['message']}" if e["path"] else e["message"] for e in errors)
        raise InvalidInput(f"invalid request: {detail}", errors) from None
    if batch:
        outputs = wrapper.predict_batch(request.inputs, request.parameters)
        response = schema.BatchResponse(outputs=outputs)
    else:
        outputs = wrapper.predict(request.inputs, request.parameters)
        response = schema.Response(outputs=outputs)
    return codec.encode(response)
