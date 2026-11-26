"""``PartialSpec``: the spec with every field optional and every leaf unchecked.

It checks only that the paths a level sets exist (a typo fails naming the field); values are
validated once, on the merged data (R-FUNC-IMP-011).
"""

from __future__ import annotations

import types
from typing import Annotated, Any, Union, get_args, get_origin

from pydantic import BaseModel, ConfigDict, create_model

from servemi_spec.models import Spec

__all__ = ["PartialSpec", "make_partial"]

_CACHE: dict[tuple[type[BaseModel], ...], type[BaseModel]] = {}


def _partial_type(annotation: Any) -> Any:
    annotation = _strip(annotation)
    origin = get_origin(annotation)
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return make_partial(annotation) | None
    if origin in (Union, types.UnionType):
        members = [m for m in get_args(annotation) if m is not type(None)]
        if members and all(isinstance(m, type) and issubclass(m, BaseModel) for m in members):
            # Kinds merged: a level may set a key of any kind (the kind itself may come from another level).
            return make_partial(*members) | None
        partials = [_partial_type(m) for m in members]
        if all(p is Any for p in partials):
            return Any
        flat: list[Any] = []
        for part in partials:
            flat.extend(get_args(part) if get_origin(part) in (Union, types.UnionType) else [part])
        return Union[tuple(dict.fromkeys(flat))]  # noqa: UP007 - built at run time
    if origin is dict:
        key, value = get_args(annotation)
        inner = _partial_type(value)
        if inner is Any:
            return Any
        return dict[key, inner] | None  # type: ignore[valid-type]
    if origin is list:
        inner = _partial_type(get_args(annotation)[0])
        if inner is Any:
            return Any
        return list[inner] | None  # type: ignore[valid-type]
    return Any


def _strip(annotation: Any) -> Any:
    while get_origin(annotation) is Annotated:
        annotation = get_args(annotation)[0]
    return annotation


def make_partial(*models: type[BaseModel]) -> type[BaseModel]:
    """A model with every field of ``models`` optional and unchecked; nested models likewise."""
    if models in _CACHE:
        return _CACHE[models]
    fields: dict[str, Any] = {}
    for model in models:
        for name, info in model.model_fields.items():
            if name in fields:
                continue
            fields[name] = (_partial_type(info.annotation), _alias_field(info.alias) if info.alias else None)
    partial = create_model(
        "Partial" + "".join(model.__name__ for model in models),
        __config__=ConfigDict(extra="forbid", populate_by_name=False),
        **fields,
    )
    _CACHE[models] = partial
    return partial


def _alias_field(alias: str) -> Any:
    from pydantic import Field

    return Field(default=None, alias=alias)


PartialSpec = make_partial(Spec)
