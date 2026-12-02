"""The suggested config (R-FUNC-IMP-007, vision D-025): what shaped a spec, as a file to feed back.

Plain nested YAML in which every leaf is one line. A leaf is *live* (an input of this run: a flag,
a missing field, or a value of a suggested config passed back in) or a *commented* line carrying
its origin. Uncommenting a line pins it at the ``--config`` level. A mapping whose leaves are all
commented is commented too.
"""

from __future__ import annotations

import json
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from servemi_spec.yamlconf import FieldPath, Merged, dump_yaml

__all__ = ["HEADER_PREFIX", "SuggestedConfig", "is_suggested_config", "render"]

HEADER_PREFIX = "# Suggested config written by"
COLUMN = 38  # where the origin marker starts

#: The order keys are written in; keys no list names follow in the order they were set.
ORDER: dict[tuple[str, ...], list[str]] = {
    (): [
        "packager",
        "package",
        "target",
        "archive",
        "deb",
        "rest",
        "importer",
        "servemi_spec",
        "metadata",
        "environment",
        "artifacts",
        "model",
        "$defs",
        "io",
        "examples",
    ],
    ("package",): ["name", "version", "env_prefix"],
    ("deb",): ["release", "arch", "install_root", "maintainer", "package_source"],
    ("rest",): ["name", "env_prefix"],
    ("metadata",): ["name", "version", "description", "authors", "license", "source", "citation", "tags"],
    ("environment",): ["name", "python", "dependencies", "index", "devices", "system"],
    ("model",): ["code", "inference_args"],
    ("model", "code"): ["dir", "entry", "steps"],
    ("io",): ["batched", "casting", "inputs", "parameters", "outputs"],
}

_COMMENTED = {"default", "user default", "extracted", "env", "suggested", "template"}

#: Structure the spec allows where a value is empty or unset (MVP-D-065): one commented entry with every
#: key, written with ``<placeholders>`` that are never valid values. Each is a whole line of its own.
TEMPLATES: dict[tuple[str, ...], list[str]] = {
    ("metadata", "citation"): ["<citation>"],
    ("metadata", "tags"): ["[<tag>]"],
    ("environment", "name"): ["<name>"],
    ("environment", "dependencies"): ["[<requirement>]"],
    ("environment", "index"): ["<index-url>"],
    ("environment", "system", "apt"): ["[<package>]"],
    ("environment", "system", "conda"): ["[<package>]"],
    ("artifacts",): ["{<name>: {source: <url>, sha256: <sha256>, size: <bytes>}}"],
    ("model", "inference_args"): ["{<name>: {type: <type>, default: <default>}}"],
    ("$defs",): ["{<Name>: {type: object, properties: {<field>: {type: <type>}}, required: [<field>]}}"],
    ("io", "parameters"): ["{<name>: {type: <type>, default: <default>}}"],
    ("examples",): [
        "[{name: <name>, request: {inputs: {<input>: <value>}, parameters: {}},"
        " response: {outputs: {<output>: <value>}}, tolerance: {atol: 0, rtol: 0}}]"
    ],
}
#: Templates written whether or not the collection is empty: the three kinds an IO field can have.
KIND_TEMPLATES = [
    "{<name>: {kind: python, schema: {type: <type>}}}",
    "{<name>: {kind: tensor, dtype: <dtype>, shape: [<size>]}}",
    "{<name>: {kind: table, columns: {<column>: {type: <type>, nullable: false}}}}",
]
SHAPE_TEMPLATE = "[{name: <name>, min: <min>, max: <max>}]"


@dataclass
class Leaf:
    value: Any
    tag: str  # live | missing | default | user default | extracted | env | suggested

    @property
    def commented(self) -> bool:
        return self.tag in _COMMENTED


@dataclass
class Raw:
    """A template's value: written as it is."""

    text: str


@dataclass
class Branch:
    children: dict[str, list[Leaf | Branch]] = field(default_factory=dict)

    def all_commented(self) -> bool:
        return all(
            entry.commented if isinstance(entry, Leaf) else entry.all_commented()
            for entries in self.children.values()
            for entry in entries
        )


@dataclass(frozen=True)
class SuggestedConfig:
    text: str
    suggestions: int


def is_suggested_config(text: str) -> bool:
    return text.startswith(HEADER_PREFIX)


def _tag(origin: str, suggested_files: Collection[str]) -> str | None:
    kind, _, detail = origin.partition(":")
    if kind == "flag":
        return "live"
    if kind == "file":
        return "live" if detail in suggested_files else None  # another config file is only named
    return {"default": "default", "user-default": "user default", "extracted": "extracted", "env": "env"}.get(
        kind
    )


def _scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, str) and "\n" in value:
        return json.dumps(value, ensure_ascii=False)  # a JSON string is a YAML flow scalar
    return dump_yaml({"k": value}).removeprefix("k: ").rstrip("\n")


def _flow_scalar(value: Any) -> str:
    text = _scalar(value)
    if isinstance(value, str) and any(c in value for c in ",[]{}") and not text.startswith(("'", '"')):
        return json.dumps(value, ensure_ascii=False)
    return text


def _flow(value: Any) -> str:
    if isinstance(value, Mapping):
        return "{" + ", ".join(f"{_flow_scalar(k)}: {_flow(v)}" for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(_flow(v) for v in value) + "]"
    return _flow_scalar(value)


def format_value(value: Any) -> str:
    """One line of YAML flow for a leaf."""
    if isinstance(value, Mapping) and value:
        return "!replace " + _flow(value)
    return _flow(value)


def _lookup(data: Any, path: FieldPath) -> Any:
    for part in path:
        data = data[part]
    return data


def _entries(root: Branch, path: Sequence[str]) -> list[Leaf | Branch]:
    node = root
    for part in path[:-1]:
        existing = [e for e in node.children.setdefault(part, []) if isinstance(e, Branch)]
        if existing:
            node = existing[0]
        else:
            branch = Branch()
            node.children[part].append(branch)
            node = branch
    return node.children.setdefault(path[-1], [])


def _add_leaf(root: Branch, path: Sequence[str], value: Any, tag: str) -> None:
    entries = _entries(root, path)
    if tag == "suggested" and isinstance(value, Mapping) and value:
        branch = Branch()
        entries.append(branch)
        for key, item in value.items():
            _add_leaf(branch, [str(key)], item, tag)
        return
    entries.append(Leaf(value, tag))


def _spec_tree(
    root: Branch, merged: Merged, suggested_files: Collection[str], prefix: tuple[str, ...]
) -> None:
    index_leaves: dict[tuple[str, ...], str] = {}
    for path, origin in merged.origins.items():
        if any(isinstance(part, int) for part in path):  # an index into a list: the list is the leaf
            cut = next(i for i, part in enumerate(path) if isinstance(part, int))
            index_leaves[tuple(str(p) for p in path[:cut])] = origin
    paths = list(merged.origins)
    for path, origin in merged.origins.items():
        if any(isinstance(part, int) for part in path):
            continue
        if isinstance(merged.data and _lookup(merged.data, path), dict) and any(
            len(other) > len(path) and other[: len(path)] == path for other in paths
        ):
            continue  # a mapping that only made sure it exists: its entries are the lines
        tag = _tag(index_leaves.get(tuple(path), origin), suggested_files)
        if tag is None:
            continue
        _add_leaf(root, [*prefix, *map(str, path)], _lookup(merged.data, path), tag)


def _empty(entries: list[Leaf | Branch]) -> bool:
    """No entry, or only an unset, empty or missing one."""
    return all(
        isinstance(e, Leaf) and (e.tag == "missing" or e.value is None or e.value == [] or e.value == {})
        for e in entries
    )


def _templates(root: Branch) -> None:
    """Add the commented template entries (MVP-D-065) beside the entries they stand for."""

    def node_at(path: tuple[str, ...]) -> Branch | None:
        node = root
        for part in path:
            branches = [e for e in node.children.get(part, []) if isinstance(e, Branch)]
            if not branches:
                return None
            node = branches[0]
        return node

    for path, lines in TEMPLATES.items():
        parent = node_at(path[:-1])
        if parent is None:
            continue
        entries = parent.children.setdefault(path[-1], [])
        if _empty(entries):
            entries.extend(Leaf(Raw(text), "template") for text in lines)
    io = node_at(("io",))
    if io is not None:
        for key in ("inputs", "outputs"):
            io.children.setdefault(key, []).extend(Leaf(Raw(text), "template") for text in KIND_TEMPLATES)

    def shapes(branch: Branch) -> None:
        for key, entries in list(branch.children.items()):
            for entry in list(entries):
                if isinstance(entry, Branch):
                    shapes(entry)
            if key == "shape" and any(isinstance(e, Leaf) and not isinstance(e.value, Raw) for e in entries):
                entries.append(Leaf(Raw(SHAPE_TEMPLATE), "template"))

    inputs_outputs = [node_at(("io", key)) for key in ("inputs", "outputs")]
    for branch in inputs_outputs:
        if branch is not None:
            shapes(branch)


def _sorted(branch: Branch, path: tuple[str, ...] = ()) -> None:
    order = ORDER.get(path, [])
    rank = {key: index for index, key in enumerate(order)}
    branch.children = dict(
        sorted(branch.children.items(), key=lambda item: rank.get(item[0], len(rank)))
    )  # stable: other keys keep their order
    for key, entries in branch.children.items():
        for entry in entries:
            if isinstance(entry, Branch):
                _sorted(entry, (*path, key))


def _lines(branch: Branch, depth: int, comment_depth: int | None) -> list[str]:
    out: list[str] = []
    for key, entries in branch.children.items():
        for entry in entries:
            commented = entry.commented if isinstance(entry, Leaf) else entry.all_commented()
            start = comment_depth if comment_depth is not None else (depth if commented else None)
            lead = "  " * depth if start is None else "# " + "  " * depth  # the `#` is always in column 0
            if isinstance(entry, Leaf):
                if entry.tag == "missing":
                    text = f"{key}:"
                elif isinstance(entry.value, Raw):
                    text = f"{key}: {entry.value.text}"
                else:
                    text = f"{key}: {format_value(entry.value)}"
                marker = "" if entry.tag == "live" else f"# {entry.tag}"
                line = lead + text
                if marker:
                    line = line.ljust(COLUMN - 1) + " " + marker
                out.append(line)
            else:
                out.append(lead + f"{key}:")
                out.extend(_lines(entry, depth + 1, start))
    return out


def render(
    *,
    command: str,
    written_at: str,
    spec: Merged | None,
    importer: Merged | None,
    missing: Sequence[FieldPath],
    suggestions: Mapping[FieldPath, Any],
    suggested_files: Collection[str],
    config_files: Sequence[str],
    importer_missing: Sequence[FieldPath] = (),
    flag: str = "--config",
    purpose: str = "re-import",
) -> SuggestedConfig:
    """The text of ``suggested-config.yaml`` and how many ``# suggested`` leaves it holds."""
    root = Branch()
    if importer is not None:
        _spec_tree(root, importer, suggested_files, ())
    if spec is not None:
        _spec_tree(root, spec, suggested_files, ())
    for path in [*importer_missing, *missing]:
        _entries(root, [str(p) for p in path]).append(Leaf(None, "missing"))
    count = 0
    for path, value in suggestions.items():
        before = _count(root)
        _add_leaf(root, [str(p) for p in path], value, "suggested")
        count += _count(root) - before
    _templates(root)
    _sorted(root)
    header = [
        f"{HEADER_PREFIX} `servemi {command}` at {written_at}.",
        f"# Pass it back with {flag} to {purpose}, or copy it out as your own file.",
        "# Commented lines are values from other levels, with their origin; uncomment one to pin it.",
    ]
    if count:
        header.append(f'# {count} suggestion{"" if count == 1 else "s"}: lines marked "# suggested".')
    header.extend(f"# config: {name}" for name in config_files)
    body = _lines(root, 0, None)
    return SuggestedConfig("\n".join([*header, *body]) + "\n", count)


def _count(branch: Branch) -> int:
    total = 0
    for entries in branch.children.values():
        for entry in entries:
            if isinstance(entry, Leaf):
                total += entry.tag == "suggested"
            else:
                total += _count(entry)
    return total
