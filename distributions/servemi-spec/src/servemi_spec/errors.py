"""Validation errors in ServeMI's one format (R-INT-004).

``<field path>: <message> (expected <type or value>)``, one per line, the path dotted with list
indexes (``io.inputs.image.shape[1].max``).
"""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

_TYPE_NAMES = {
    "string": "a string",
    "int": "an integer",
    "float": "a number",
    "bool": "a boolean",
    "list": "a list",
    "tuple": "a list",
    "dict": "a mapping",
    "mapping": "a mapping",
    "model": "a mapping",
    "none": "null",
}


def field_path(loc: tuple[Any, ...]) -> str:
    """``("io", "inputs", "image", "shape", 1, "max")`` -> ``io.inputs.image.shape[1].max``."""
    path = ""
    for part in loc:
        if part == "[key]":  # an error on a mapping key: the key is already in the path
            continue
        if isinstance(part, int):
            path += f"[{part}]"
        else:
            path += f".{part}" if path else str(part)
    return path or "(document)"


def _got(value: Any) -> str:
    name = {type(None): "null", dict: "a mapping", list: "a list"}.get(type(value))
    if name is None:
        name = {str: "a string", bool: "a boolean", int: "an integer", float: "a number"}.get(type(value))
    return name or type(value).__name__


def _describe(error: dict[str, Any]) -> str:
    kind: str = error["type"]
    ctx = error.get("ctx") or {}
    message: str = error["msg"]
    if kind == "missing":
        return "field required"
    if kind == "extra_forbidden":
        return "unknown field"
    if kind == "literal_error":
        return f"invalid value {error['input']!r} (expected {ctx.get('expected', 'a listed value')})"
    if kind in {"greater_than_equal", "greater_than", "less_than_equal", "less_than"}:
        word = {
            "greater_than_equal": "at least",
            "greater_than": "more than",
            "less_than_equal": "at most",
            "less_than": "less than",
        }[kind]
        bound = next(iter(ctx.values()), "")
        return f"{error['input']!r} is out of range (expected {word} {bound})"
    if kind in {"string_too_short", "string_too_long", "too_short", "too_long"}:
        limit = ctx.get("min_length", ctx.get("max_length", ctx.get("actual_length")))
        side = "at least" if "short" in kind else "at most"
        what = "character" if kind.startswith("string") else "item"
        what += "" if limit == 1 else "s"
        return f"too {'short' if 'short' in kind else 'long'} (expected {side} {limit} {what})"
    if kind == "string_pattern_mismatch":
        return f"{error['input']!r} doesn't match (expected pattern {ctx.get('pattern')})"
    if kind.endswith("_type") or kind.endswith("_parsing") or kind.endswith("_from_float"):
        base = kind.split("_")[0]
        expected = _TYPE_NAMES.get(base, base)
        return f"wrong type: got {_got(error['input'])} (expected {expected})"
    if kind in {"value_error", "assertion_error"}:
        return message.removeprefix("Value error, ").removeprefix("Assertion failed, ")
    return message


def format_errors(error: ValidationError) -> list[str]:
    """One line per error, in the order pydantic found them."""
    return [f"{field_path(item['loc'])}: {_describe(item)}" for item in error.errors()]


class SpecError(ValueError):
    """A spec (or part of one) is invalid. ``errors`` has one line per problem."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("\n".join(errors))
