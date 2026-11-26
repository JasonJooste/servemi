"""Validation of JSON values against the JSON Schema subset ServeMI uses.

This is not a general JSON Schema validator: it knows the keywords of the python kind (MVP-D-004)
plus the ones the tensor and table schemas of :mod:`servemi_spec.export` use, and nothing else. It
checks defaults and inline examples when a spec is loaded; the test suite checks it against the
independent ``jsonschema`` package.
"""

from __future__ import annotations

import datetime
import json
import math
import re
from collections.abc import Mapping
from typing import Any

from servemi_spec.names import decode_base64

__all__ = ["validate"]

_NON_FINITE = ("NaN", "Infinity", "-Infinity")


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_integer(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    return isinstance(value, int) or (
        isinstance(value, float) and math.isfinite(value) and value.is_integer()
    )


_TYPE_CHECKS = {
    "string": lambda v: isinstance(v, str),
    "integer": _is_integer,
    "number": _is_number,
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
    "array": lambda v: isinstance(v, list),
    "object": lambda v: isinstance(v, Mapping),
}


def _kind(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "a boolean"
    if isinstance(value, (int, float)):
        return "a number"
    if isinstance(value, str):
        return "a string"
    if isinstance(value, list):
        return "a list"
    if isinstance(value, Mapping):
        return "a mapping"
    return type(value).__name__


def _join(path: str, part: str | int) -> str:
    if isinstance(part, int):
        return f"{path}[{part}]"
    return f"{path}.{part}" if path else part


def _check_format(fmt: str, value: str) -> str | None:
    try:
        if fmt == "date-time":
            parsed = datetime.datetime.fromisoformat(value)
            if parsed.tzinfo is None:
                return "a date-time needs a UTC offset (ISO 8601, e.g. 2026-11-26T10:00:00+00:00)"
        elif fmt == "date":
            datetime.date.fromisoformat(value)
        elif fmt == "time":
            datetime.time.fromisoformat(value)
    except ValueError:
        return f"not an ISO 8601 {fmt}"
    return None


def validate(
    instance: Any,
    schema: Mapping[str, Any],
    *,
    defs: Mapping[str, Any] | None = None,
    path: str = "",
) -> list[tuple[str, str]]:
    """Return ``(path, message)`` for every way ``instance`` breaks ``schema``; empty when valid.

    ``$ref`` ``#/$defs/<Name>`` is looked up in ``defs``. Paths are dotted with list indexes,
    relative to ``path``.
    """
    errors: list[tuple[str, str]] = []
    _validate(instance, schema, defs or {}, path, errors)
    return errors


def _validate(
    instance: Any,
    schema: Mapping[str, Any],
    defs: Mapping[str, Any],
    path: str,
    errors: list[tuple[str, str]],
) -> None:
    def fail(message: str, at: str = path) -> None:
        errors.append((at, message))

    if "$ref" in schema:
        name = schema["$ref"].rsplit("/", 1)[-1]
        if name not in defs:
            fail(f"unknown record '{name}'")
        else:
            _validate(instance, defs[name], defs, path, errors)
        return
    if "anyOf" in schema:
        for member in schema["anyOf"]:
            trial: list[tuple[str, str]] = []
            _validate(instance, member, defs, path, trial)
            if not trial:
                return
        fail(f"{_kind(instance)} matches none of the allowed types")
        return
    if "const" in schema and (
        instance != schema["const"] or isinstance(instance, bool) != isinstance(schema["const"], bool)
    ):
        fail(f"expected {json.dumps(schema['const'])}")
        return
    if "enum" in schema and not any(
        instance == member and isinstance(instance, bool) == isinstance(member, bool)
        for member in schema["enum"]
    ):
        fail("expected one of " + ", ".join(json.dumps(member) for member in schema["enum"]))
        return
    schema_type = schema.get("type")
    if schema_type is not None and not _TYPE_CHECKS[schema_type](instance):
        fail(f"expected {_ARTICLE[schema_type]}, got {_kind(instance)}")
        return

    if schema_type in ("integer", "number"):
        for keyword, ok, phrase in (
            ("minimum", lambda v, b: v >= b, "at least"),
            ("maximum", lambda v, b: v <= b, "at most"),
            ("exclusiveMinimum", lambda v, b: v > b, "more than"),
            ("exclusiveMaximum", lambda v, b: v < b, "less than"),
        ):
            if keyword in schema and not ok(instance, schema[keyword]):
                fail(f"{instance} is out of range (expected {phrase} {schema[keyword]})")
    elif schema_type == "string":
        if "minLength" in schema and len(instance) < schema["minLength"]:
            fail(f"too short (expected at least {schema['minLength']} characters)")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            fail(f"too long (expected at most {schema['maxLength']} characters)")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            fail(f"doesn't match (expected pattern {schema['pattern']})")
        if "format" in schema:
            problem = _check_format(schema["format"], instance)
            if problem:
                fail(problem)
        if schema.get("contentEncoding") == "base64":
            try:
                decode_base64(instance)
            except ValueError as error:
                fail(str(error))
    elif schema_type == "array":
        if "minItems" in schema and len(instance) < schema["minItems"]:
            fail(f"too short (expected at least {schema['minItems']} items)")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            fail(f"too long (expected at most {schema['maxItems']} items)")
        prefix = schema.get("prefixItems", [])
        for index, item in enumerate(instance):
            if index < len(prefix):
                _validate(item, prefix[index], defs, _join(path, index), errors)
            elif "items" in schema:
                _validate(item, schema["items"], defs, _join(path, index), errors)
    elif schema_type == "object":
        properties = schema.get("properties")
        additional = schema.get("additionalProperties", True)
        if properties is not None:
            for name in schema.get("required", []):
                if name not in instance:
                    fail("field required", _join(path, name))
            for name, value in instance.items():
                if name in properties:
                    _validate(value, properties[name], defs, _join(path, name), errors)
                elif additional is False:
                    fail("unknown field", _join(path, name))
                elif isinstance(additional, Mapping):
                    _validate(value, additional, defs, _join(path, name), errors)
        elif isinstance(additional, Mapping):
            for name, value in instance.items():
                _validate(value, additional, defs, _join(path, name), errors)


_ARTICLE = {
    "string": "a string",
    "integer": "an integer",
    "number": "a number",
    "boolean": "a boolean",
    "null": "null",
    "array": "a list",
    "object": "a mapping",
}
