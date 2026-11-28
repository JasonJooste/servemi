"""The pieces of a prediction (MVP-D-009), which a generated ``predict`` strings together.

The steps module gives ``load``, ``preprocess`` and ``postprocess``; this file does the rest:
batching (a model that isn't batched is called per item; a batched one gets a single item as a
batch of one), the checks that make an invalid request never reach the model, turning whatever
the model raises into a :class:`ModelFailure`, and :func:`run_json`, which turns a request
document into a response document.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import ModuleType
from typing import Any

import numpy as np
import pandas as pd
from pydantic import BaseModel, ValidationError

from . import codec_json as codec
from .wire import InvalidInput, ModelFailure, WireError, errors_from_validation

__all__ = [
    "batch_size",
    "check_batch_sizes",
    "check_type",
    "first_of_batch",
    "join_items",
    "parameters_or_default",
    "require_items",
    "run_json",
    "run_steps",
    "single_as_batch",
    "split_batch",
]


def _is_array(value: Any) -> bool:
    return isinstance(value, np.ndarray)


def _is_frame(value: Any) -> bool:
    return isinstance(value, pd.DataFrame)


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


def require_items(inputs: BaseModel) -> int:
    """The size of a batch; a batch with no item fails."""
    count = check_batch_sizes(inputs) if type(inputs).model_fields else 0
    if count == 0:
        raise InvalidInput("inputs: a batch needs at least 1 item")
    return count


def single_as_batch(inputs: BaseModel, batch_class: type[BaseModel]) -> BaseModel:
    """One item as a batch of one."""
    return batch_class(
        **{name: _single_of_batch(getattr(inputs, name)) for name in type(inputs).model_fields}
    )


def first_of_batch(batch: BaseModel, item_class: type[BaseModel]) -> BaseModel:
    return item_class(**{name: _first(getattr(batch, name)) for name in type(batch).model_fields})


def check_type(value: Any, expected: type[BaseModel], method: str) -> None:
    if not isinstance(value, expected):
        name = expected.__name__
        raise TypeError(
            f"{method} takes {name}, not {type(value).__name__}; use {name}(**d) or {name}.model_validate(d)"
        )


def parameters_or_default(parameters: BaseModel | None, params_class: type[BaseModel]) -> BaseModel:
    """The parameters given, or the defaults when there are none (they must all have one)."""
    if parameters is None:
        try:
            return params_class()
        except ValidationError as error:
            errors = errors_from_validation(error, ("parameters",))
            raise InvalidInput("parameters are required: " + errors[0]["path"], errors) from None
    check_type(parameters, params_class, "predict")
    return parameters


def run_steps(
    steps: ModuleType, model: Any, inputs: BaseModel, parameters: BaseModel, outputs_class: type[BaseModel]
) -> BaseModel:
    """``preprocess``, the model, ``postprocess``; what the model raises is a :class:`ModelFailure`."""
    try:
        args, kwargs = steps.preprocess(inputs, parameters)
        raw = model(*args, **kwargs)
        mapping = steps.postprocess(raw)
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


def run_json(wrapper: Any, body: bytes | str, *, batch: bool) -> bytes:
    """A request document to a response document: the one place that turns text into calls on the
    wrapper's ``predict`` or ``predict_batch`` (the CLI, serve sessions and REST all use it)."""
    schema = wrapper.info.schema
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
