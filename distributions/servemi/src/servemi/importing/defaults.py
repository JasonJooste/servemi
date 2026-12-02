"""Defaults and user defaults (R-FUNC-IMP-005, R-FUNC-IMP-010; the table is MVP-V-005).

A *field default* is the lowest level: an assignment with origin ``default`` and a reason. Two
defaults depend on what the other levels say, so they are applied after the merge (:func:`late_defaults`):
the index of an accelerator dependency, and the keys of an example or a table column a level left out.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from packaging.requirements import InvalidRequirement, Requirement
from packaging.utils import canonicalize_name

from servemi.config.documents import load_config_files, spec_document
from servemi.settings import user_config_dir
from servemi_spec import INDEX_TABLE, SPEC_VERSION
from servemi_spec.yamlconf import Assignment, FieldPath, Level, Merged

__all__ = ["field_defaults", "late_defaults", "user_defaults_level"]

USER_DEFAULT = "user-default"


def field_defaults() -> list[tuple[Assignment, str]]:
    """The defaults every importer shares, each with the reason it is logged with."""

    def default(path: FieldPath, value: Any, reason: str) -> tuple[Assignment, str]:
        return Assignment(path, value, "default"), reason

    return [
        default(("servemi_spec",), SPEC_VERSION, "the spec version of this ServeMI"),
        default(("metadata", "tags"), [], "no tags"),
        default(("metadata", "citation"), None, "no citation"),
        default(("environment", "name"), None, "an unnamed environment"),
        default(("environment", "devices"), ["cpu"], "the only device class in the MVP"),
        default(("environment", "system", "apt"), [], "no system dependencies"),
        default(("environment", "system", "conda"), [], "no conda dependencies"),
        default(("io", "casting"), "safe", "values are cast only where numpy calls it safe"),
    ]


def user_defaults_level(environ: Mapping[str, str]) -> Level | None:
    """``~/.config/servemi/defaults.yaml``: spec fields only (R-FUNC-IMP-010)."""
    path = user_config_dir(environ) / "defaults.yaml"
    if not path.is_file():
        return None
    levels = load_config_files([path], {"spec": spec_document()})
    if not levels["spec"]:
        return None
    return Level(
        f"user defaults {path}",
        [Assignment(a.path, a.value, f"{USER_DEFAULT}:{path}") for a in levels["spec"][0].assignments],
    )


def index_default(dependencies: Any) -> str | None:
    """``environment.index`` from the index table: the CPU index when a dependency needs one."""
    if not isinstance(dependencies, list):
        return None
    for text in dependencies:
        try:
            name = canonicalize_name(Requirement(str(text)).name)
        except InvalidRequirement:
            continue  # the spec's own check reports it
        if name in INDEX_TABLE:
            return INDEX_TABLE[name]
    return None


def late_defaults(merged: Merged) -> list[tuple[FieldPath, Any, str]]:
    """Apply the defaults that depend on the merged data, in place. Returns what was applied."""
    data = merged.data
    applied: list[tuple[FieldPath, Any, str]] = []

    def apply(path: FieldPath, container: dict[str, Any], key: str, value: Any, reason: str) -> None:
        container[key] = value
        applied.append((path, value, reason))
        if not any(isinstance(part, int) for part in path):  # inside a list, the list is the leaf
            merged.origins[path] = "default"

    environment = data.get("environment")
    if isinstance(environment, dict) and "index" not in environment:
        index = index_default(environment.get("dependencies"))
        reason = (
            "no dependency needs an accelerator index" if index is None else "a dependency needs a CPU index"
        )
        apply(("environment", "index"), environment, "index", index, reason)

    authors = (data.get("metadata") or {}).get("authors") if isinstance(data.get("metadata"), dict) else None
    for number, author in enumerate(authors if isinstance(authors, list) else []):
        if isinstance(author, dict) and "email" not in author:
            apply(("metadata", "authors", number, "email"), author, "email", None, "no email address")

    examples = data.get("examples")
    if isinstance(examples, list):
        for number, example in enumerate(examples):
            if not isinstance(example, dict):
                continue
            base: FieldPath = ("examples", number)
            if "name" not in example:
                apply((*base, "name"), example, "name", f"example-{number + 1}", "numbered by position")
            if "tolerance" not in example:
                apply((*base, "tolerance"), example, "tolerance", {"atol": 0.0, "rtol": 0.0}, "exact")
            if "response" not in example:
                apply((*base, "response"), example, "response", None, "no expected response")
            request = example.get("request")
            if isinstance(request, dict) and "parameters" not in request:
                apply((*base, "request", "parameters"), request, "parameters", {}, "no parameters")

    io = data.get("io")
    for section in ("inputs", "outputs"):
        fields = io.get(section) if isinstance(io, dict) else None
        if not isinstance(fields, dict):
            continue
        for name, field in fields.items():
            if isinstance(field, dict) and "description" not in field:
                apply(("io", section, name, "description"), field, "description", None, "no description")
            columns = (
                field.get("columns") if isinstance(field, dict) and field.get("kind") == "table" else None
            )
            if not isinstance(columns, dict):
                continue
            for column_name, column in columns.items():
                if isinstance(column, dict) and "nullable" not in column:
                    path = ("io", section, name, "columns", column_name, "nullable")
                    apply(path, column, "nullable", False, "a column is not nullable unless it says so")
    return applied
