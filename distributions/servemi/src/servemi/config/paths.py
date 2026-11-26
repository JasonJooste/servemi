"""Walking a pydantic model by field path, for the checks the levels need.

``path_exists`` says how much of a path names real fields (a typo is caught at the level that has
it, naming its origin); ``string_mode`` says whether a field takes text as it is, so that
``SERVEMI__SPEC__METADATA__VERSION=1.10`` stays ``"1.10"`` and not ``1.1``.
"""

from __future__ import annotations

import types
from typing import Annotated, Any, Literal, Union, get_args, get_origin

from pydantic import BaseModel

from servemi_spec._runtime.yamlconf import FieldPath

__all__ = ["path_exists", "string_mode"]

ANY = object()  # "anything may follow": a free-form schema, or a type this walk doesn't look into


def _members(annotation: Any) -> list[Any]:
    """The alternatives of an annotation, without ``Annotated`` wrappers and ``None``."""
    origin = get_origin(annotation)
    if origin is Annotated:
        return _members(get_args(annotation)[0])
    if origin in (Union, types.UnionType):
        found: list[Any] = []
        for member in get_args(annotation):
            if member is not type(None):
                found.extend(_members(member))
        return found
    return [annotation]


def _nullable(annotation: Any) -> bool:
    origin = get_origin(annotation)
    if origin is Annotated:
        return _nullable(get_args(annotation)[0])
    if origin in (Union, types.UnionType):
        return any(member is type(None) or _nullable(member) for member in get_args(annotation))
    return False


def _step(annotation: Any, segment: str | int) -> Any | None:
    """The annotation of ``segment`` inside ``annotation``; ``None`` when there is no such thing."""
    steps: list[Any] = []
    for member in _members(annotation):
        origin = get_origin(member)
        if member is Any or member is object:
            return ANY
        if isinstance(member, type) and issubclass(member, BaseModel) and isinstance(segment, str):
            for name, info in member.model_fields.items():
                if segment in (name, info.alias):
                    steps.append(info.annotation)
                    break
        elif origin is dict and isinstance(segment, str):
            steps.append(get_args(member)[1])
        elif origin is list and isinstance(segment, int):
            steps.append(get_args(member)[0])
    if not steps:
        return None
    return steps[0] if len(steps) == 1 else Union[tuple(steps)]  # noqa: UP007 - built at run time


def _walk(model: type[BaseModel], path: FieldPath) -> tuple[int, Any]:
    annotation: Any = model
    for index, segment in enumerate(path):
        found = _step(annotation, segment)
        if found is None:
            return index, None
        if found is ANY:
            return len(path), ANY
        annotation = found
    return len(path), annotation


def path_exists(model: type[BaseModel], path: FieldPath) -> int:
    """How many leading segments of ``path`` exist in ``model``; ``len(path)`` when all of them do."""
    return _walk(model, path)[0]


def string_mode(model: type[BaseModel], path: FieldPath) -> str | None:
    """``"raw"`` for a string field, ``"nullable"`` for an optional one, else ``None``."""
    count, annotation = _walk(model, path)
    if count != len(path) or annotation in (None, ANY):
        return None
    members = _members(annotation)
    if not members or not all(_is_text(member) for member in members):
        return None
    return "nullable" if _nullable(annotation) else "raw"


def _is_text(annotation: Any) -> bool:
    if annotation is str:
        return True
    if get_origin(annotation) is Literal:
        return all(isinstance(value, str) for value in get_args(annotation))
    return isinstance(annotation, type) and issubclass(annotation, str)
