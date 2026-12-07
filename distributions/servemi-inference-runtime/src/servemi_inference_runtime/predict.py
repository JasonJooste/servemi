"""The batching helpers a generated ``predict`` calls (MVP-D-009), and :func:`run_json`.

A model that isn't batched is called per item (:func:`split_batch`, :func:`join_items`); a
batched one gets a single item as a batch of one (:func:`single_as_batch`, :func:`first_of_batch`).
The checks here make an invalid request fail before it reaches the model.
"""

from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd
from pydantic import BaseModel, ValidationError

from . import codec_json as codec
from .wire import InvalidInput, errors_from_validation

__all__ = [
    "batch_size",
    "check_batch_sizes",
    "check_type",
    "first_of_batch",
    "join_items",
    "parameters_or_default",
    "require_items",
    "run_json",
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


def run_json(
    body: bytes | str,
    request_class: type[BaseModel],
    predict: Callable[[Any, Any], BaseModel],
    response_class: type[BaseModel],
) -> bytes:
    """A request document to a response document: decode ``body`` as ``request_class``, call
    ``predict`` (the model's ``predict`` or ``predict_batch``) and encode its outputs as
    ``response_class``. The CLI, serve sessions and the example runner all go through it."""
    try:
        request = codec.decode(body, request_class)
    except ValidationError as error:
        errors = errors_from_validation(error)
        detail = "; ".join(f"{e['path']}: {e['message']}" if e["path"] else e["message"] for e in errors)
        raise InvalidInput(f"invalid request: {detail}", errors) from None
    outputs = predict(request.inputs, request.parameters)
    return codec.encode(response_class(outputs=outputs))
