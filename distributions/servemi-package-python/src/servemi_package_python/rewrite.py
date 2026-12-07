"""Rewriting the user's imports to absolute ``<mod>._model`` imports (MVP-D-017, MVP-V-009).

Copied user code imports its own modules by top-level name (``from knn.util import f``), a name that
doesn't exist in the installed package. Every import of one of the code directory's top-level
modules or packages is rewritten, on the same line (so line numbers stay), at the positions
:mod:`ast` reports. Relative imports, imports of other modules and string-based imports
(``importlib.import_module("knn.x")``) are left alone.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Collection
from pathlib import Path

__all__ = ["rewrite_imports", "top_level_names"]


def top_level_names(code: Path) -> frozenset[str]:
    """The names a user's import can start with: the ``*.py`` modules and directories of ``code``."""
    names: set[str] = set()
    for entry in code.iterdir():
        if entry.name.startswith((".", "__")):
            continue
        if entry.is_file() and entry.suffix == ".py":
            names.add(entry.stem)
        elif entry.is_dir() and any(entry.rglob("*.py")):
            names.add(entry.name)
    return frozenset(names)


def _statement_import(alias: ast.alias, base: str, own: Collection[str]) -> str:
    first = alias.name.split(".")[0]
    if first not in own:
        return f"import {alias.name}" + (f" as {alias.asname}" if alias.asname else "")
    parts = alias.name.split(".")
    if len(parts) == 1:
        return f"from {base} import {first}" + (f" as {alias.asname}" if alias.asname else "")
    if alias.asname:
        return f"from {base}.{'.'.join(parts[:-1])} import {parts[-1]} as {alias.asname}"
    return f"import {base}.{alias.name}; from {base} import {first}"


def rewrite_imports(source: str, module: str, own: Collection[str]) -> str:
    """``source`` with its imports of the names in ``own`` rewritten under ``<module>._model``."""
    base = f"{module}._model"
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return source  # the user's file; it fails where it is used, as it would have anywhere
    lines = source.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line.encode("utf-8")))
    raw = source.encode("utf-8")
    edits: list[tuple[int, int, str]] = []  # (start byte, end byte, replacement)

    def position(line: int, column: int) -> int:
        return offsets[line - 1] + column

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            if node.module.split(".")[0] not in own:
                continue
            start = position(node.lineno, node.col_offset)
            end = position(node.end_lineno or node.lineno, node.end_col_offset or 0)
            statement = raw[start:end].decode("utf-8")
            match = re.match(r"from(\s+)" + re.escape(node.module), statement)
            if match is None:  # not written in the plain form: leave it
                continue
            at = start + len(statement[: match.end(1)].encode("utf-8"))
            edits.append((at, at + len(node.module.encode("utf-8")), f"{base}.{node.module}"))
        elif isinstance(node, ast.Import):
            if not any(alias.name.split(".")[0] in own for alias in node.names):
                continue
            start = position(node.lineno, node.col_offset)
            end = position(node.end_lineno or node.lineno, node.end_col_offset or 0)
            newlines = raw[start:end].count(b"\n")
            text = "; ".join(_statement_import(alias, base, own) for alias in node.names) + "\n" * newlines
            edits.append((start, end, text))
    for start, end, text in sorted(edits, reverse=True):
        raw = raw[:start] + text.encode("utf-8") + raw[end:]
    return raw.decode("utf-8")
