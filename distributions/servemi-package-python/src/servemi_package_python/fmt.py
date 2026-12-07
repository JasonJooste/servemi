"""Laying out generated expressions the way ``ruff format`` does (MVP-V-009).

The generated package is checked with ``ruff format --check``, and generation itself never runs
ruff (it must stay deterministic and need no formatter). So the few constructs the generator builds
from data (annotated IO types, ``Field`` calls) are laid out here by the same three rules: one line
when it fits; else the brackets' content on one indented line, without a trailing comma, when that
fits; else one item per line with a trailing comma.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

WIDTH = 100
INDENT = "    "

__all__ = ["Bracketed", "call", "layout", "literal", "subscript"]


@dataclass(frozen=True)
class Bracketed:
    head: str  # text before the opening bracket
    items: tuple[Any, ...]  # each a str or a Bracketed
    open: str = "("
    close: str = ")"
    one_tuple: bool = False  # a one-item tuple needs its comma even when flat

    def flat(self) -> str:
        inner = ", ".join(_flat(item) for item in self.items)
        if self.one_tuple:
            inner += ","
        return f"{self.head}{self.open}{inner}{self.close}"


def _flat(node: Any) -> str:
    return node.flat() if isinstance(node, Bracketed) else str(node)


def call(head: str, *items: Any) -> Bracketed:
    return Bracketed(head, tuple(items))


def subscript(head: str, *items: Any) -> Bracketed:
    return Bracketed(head, tuple(items), "[", "]")


def literal(value: Any, key: str = "") -> Any:
    """A Python literal as a node (``key`` is its ``"key": `` prefix inside a dict)."""
    from servemi_spec import pykind

    head = f"{pykind._lit(key)}: " if key else ""
    if isinstance(value, dict):
        return Bracketed(head, tuple(literal(v, k) for k, v in value.items()), "{", "}")
    if isinstance(value, list):
        return Bracketed(head, tuple(literal(v) for v in value), "[", "]")
    if isinstance(value, tuple):
        return Bracketed(head, tuple(literal(v) for v in value), "(", ")", one_tuple=len(value) == 1)
    return f"{head}{pykind._lit(value)}"


def layout(prefix: str, node: Any, depth: int = 0, suffix: str = "") -> str:
    """``prefix + node + suffix`` laid out at indentation ``depth`` (the prefix starts the first line)."""
    pad = INDENT * depth
    flat = f"{pad}{prefix}{_flat(node)}{suffix}"
    if len(flat) <= WIDTH or not isinstance(node, Bracketed):
        return flat
    body_pad = INDENT * (depth + 1)
    body = ", ".join(_flat(item) for item in node.items)
    if len(body_pad) + len(body) <= WIDTH and not node.one_tuple:
        return f"{pad}{prefix}{node.head}{node.open}\n{body_pad}{body}\n{pad}{node.close}{suffix}"
    lines = [f"{pad}{prefix}{node.head}{node.open}"]
    for item in node.items:
        lines.append(layout("", item, depth + 1, ","))
    lines.append(f"{pad}{node.close}{suffix}")
    return "\n".join(lines)
