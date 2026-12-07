"""Field-path flags (MVP-D-013, R-INT-005).

ServeMI's own parser takes every ``--<path> <value>`` (or ``--<path>=<value>``) whose first segment
is a field of one of the documents a command builds, before the command's options go to the
pydantic-settings parser. These flags are never in ``--help``; the docs page `docs/guide/reference/flags.md`
lists them.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from servemi.errors import ServemiError

__all__ = ["split_field_flags"]

_FIRST = re.compile(r"^--([^.\[=\s]+)")


def split_field_flags(
    argv: Sequence[str], scopes: Mapping[str, frozenset[str]]
) -> tuple[dict[str, list[tuple[str, str]]], list[str]]:
    """Take the field flags out of ``argv``.

    ``scopes`` maps a scope name to the first segments of its fields (snake_case: a kebab-case
    flag segment matches too, and so does a snake_case one, which is then refused later with the
    kebab-case spelling to use). Returns ``({scope: [(flag, value), …]}, the remaining arguments)``.
    """
    found: dict[str, list[tuple[str, str]]] = {scope: [] for scope in scopes}
    rest: list[str] = []
    errors: list[str] = []
    index = 0
    while index < len(argv):
        token = argv[index]
        index += 1
        match = _FIRST.match(token)
        scope = None
        if match:
            first = match.group(1).replace("-", "_")
            scope = next((name for name, firsts in scopes.items() if first in firsts), None)
        if scope is None:
            rest.append(token)
            continue
        if "=" in token:
            flag, value = token.split("=", 1)
        elif index < len(argv):
            flag, value = token, argv[index]
            index += 1
        else:
            errors.append(f"{token} needs a value")
            continue
        found[scope].append((flag, value))
    if errors:
        raise ServemiError(errors)
    return found, rest
