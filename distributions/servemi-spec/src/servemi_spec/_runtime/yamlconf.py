# SPDX-License-Identifier: MIT-0
"""Strict YAML 1.2 reading and writing for specs and configuration files (MVP-D-003).

The same file is used by ServeMI and copied into every generated package, so it imports only the
standard library and ruamel.yaml. Reading is strict:

* YAML 1.2 core schema: ``yes``/``no`` are strings, ``1e-2`` is a float, and there are no
  timestamps (a date stays text);
* duplicate keys fail;
* every tag fails except ``!replace``, which marks a mapping that replaces, rather than merges
  with, the one below it. A :class:`Replace` is a ``dict``.

Writing is deterministic: block style, mapping order kept, one line per list of scalars.

The second half of the file is the level loader (MVP-D-025): every configuration source (files,
environment variables, flags) is turned into a list of *assignments*, and the levels are merged,
lowest first, by one rule, which also records the origin of every value. The last part is the table
of what each kind of configuration holds, so that every document says the same thing about a field
that belongs elsewhere. Its "scopes" are the three configuration scopes of R-FUNC-CFG-003 that are
documents (the spec, the package config, runtime config) and ServeMI's two other kinds of setting
(its own settings, an importer's settings); request parameters are never configuration.
"""

from __future__ import annotations

import io
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.constructor import ConstructorError, DuplicateKeyError
from ruamel.yaml.error import YAMLError
from ruamel.yaml.nodes import MappingNode
from ruamel.yaml.representer import RepresenterError
from ruamel.yaml.resolver import VersionedResolver

__all__ = [
    "Assignment",
    "Level",
    "LevelError",
    "Merged",
    "FieldPath",
    "Replace",
    "SCOPES",
    "SCOPE_TOP_LEVEL",
    "StringMode",
    "YamlError",
    "assignments_from_env",
    "assignments_from_flags",
    "assignments_from_mapping",
    "check_level",
    "dump_yaml",
    "env_names",
    "explain_unknown",
    "format_path",
    "load_yaml",
    "load_yaml_file",
    "merge_levels",
    "parse_path",
    "scopes_of",
    "to_plain",
]

_YAML11_WORDS = frozenset({"y", "yes", "n", "no", "on", "off"})
_SCALARS = (str, int, float, bool, type(None))


class YamlError(ValueError):
    """The text isn't valid strict YAML. ``str()`` says what and where."""


class Replace(dict):
    """A mapping tagged ``!replace``: it replaces the lower level's value instead of merging."""


class _Resolver(VersionedResolver):
    """YAML 1.2 core resolver without timestamps: a date stays a string."""

    @property
    def versioned_resolver(self) -> Any:
        resolvers = super().versioned_resolver
        for first, candidates in resolvers.items():
            resolvers[first] = [
                (tag, regexp) for tag, regexp in candidates if not str(tag).endswith(":timestamp")
            ]
        return resolvers


def _new_yaml() -> YAML:
    yaml = YAML(typ="safe", pure=True)
    yaml.Resolver = _Resolver
    yaml.allow_duplicate_keys = False
    yaml.default_flow_style = False
    yaml.width = 1_000_000
    yaml.indent(mapping=2, sequence=4, offset=2)
    yaml.sort_base_mapping_type_on_output = False
    yaml.constructor.add_constructor("!replace", _construct_replace)
    yaml.representer.add_representer(Replace, _represent_replace)
    yaml.representer.add_representer(list, _represent_list)
    yaml.representer.add_representer(tuple, _represent_list)
    yaml.representer.add_representer(str, _represent_str)
    return yaml


def _construct_replace(constructor: Any, node: Any) -> Replace:
    if not isinstance(node, MappingNode):
        raise ConstructorError(None, None, "!replace applies to a mapping", node.start_mark)
    return Replace(constructor.construct_mapping(node, deep=True))


def _represent_replace(representer: Any, data: Replace) -> Any:
    return representer.represent_mapping("!replace", dict(data))


def _represent_list(representer: Any, data: list | tuple) -> Any:
    flow = all(isinstance(item, _SCALARS) for item in data)
    return representer.represent_sequence("tag:yaml.org,2002:seq", list(data), flow_style=flow)


def _represent_str(representer: Any, data: str) -> Any:
    # YAML 1.1 readers take these as booleans: quote them so that other tools agree with us.
    style = '"' if data.lower() in _YAML11_WORDS else None
    return representer.represent_scalar("tag:yaml.org,2002:str", data, style=style)


def to_plain(value: Any) -> Any:
    """Plain ``dict``/``list`` copy of loaded data; a :class:`Replace` is kept as is."""
    if isinstance(value, Replace):
        return Replace({key: to_plain(item) for key, item in value.items()})
    if isinstance(value, Mapping):
        return {key: to_plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_plain(item) for item in value]
    return value


def _describe(error: YAMLError) -> str:
    mark = getattr(error, "problem_mark", None)
    where = f"line {mark.line + 1}, column {mark.column + 1}: " if mark is not None else ""
    problem = getattr(error, "problem", None) or str(error).splitlines()[0]
    context = getattr(error, "context", None)
    if isinstance(error, DuplicateKeyError):
        return f"{where}{problem}"
    if context and "tag" not in str(problem):
        return f"{where}{context}: {problem}"
    return f"{where}{problem}"


def load_yaml(text: str | bytes, *, source: str = "<string>") -> Any:
    """Load one YAML document strictly. Raises :class:`YamlError` naming ``source``."""
    try:
        return _new_yaml().load(text)
    except YAMLError as error:
        raise YamlError(f"{source}: {_describe(error)}") from None


def load_yaml_file(path: str | Path) -> Any:
    path = Path(path)
    return load_yaml(path.read_bytes(), source=str(path))


def dump_yaml(data: Any) -> str:
    """Write ``data`` as block-style YAML, lists of scalars on one line, ``\\n`` line ends."""
    buffer = io.StringIO()
    try:
        _new_yaml().dump(data, buffer)
    except RepresenterError as error:
        raise YamlError(str(error)) from None
    return re.sub(r"\r\n?", "\n", buffer.getvalue())


# --- levels ---------------------------------------------------------------------------------

FieldPath = tuple[str | int, ...]
"""A path into a document: keys and list indexes, ``("io", "inputs", "image", "shape", 1, "max")``."""


class LevelError(ValueError):
    """A level is invalid or levels can't be merged. ``errors`` has one line per problem."""

    def __init__(self, errors: Sequence[str]) -> None:
        self.errors = list(errors)
        super().__init__("\n".join(self.errors))


def format_path(path: FieldPath) -> str:
    """``("io", "shape", 1, "max")`` -> ``io.shape[1].max``."""
    text = ""
    for part in path:
        if isinstance(part, int):
            text += f"[{part}]"
        else:
            text += f".{part}" if text else part
    return text or "(document)"


_SEGMENT = re.compile(r"[^.\[\]]+|\[\d+\]")
_PATH = re.compile(r"[^.\[\]]+(?:\.[^.\[\]]+|\[\d+\])*")


def parse_path(text: str) -> FieldPath:
    """``io.shape[1].max`` -> ``("io", "shape", 1, "max")``; the inverse of :func:`format_path`."""
    if not _PATH.fullmatch(text):
        raise ValueError(f"{text!r} is not a field path")
    return tuple(int(token[1:-1]) if token.startswith("[") else token for token in _SEGMENT.findall(text))


@dataclass(frozen=True)
class Assignment:
    """One value set at one path by one source. ``origin`` says by what (``env:SERVEMI__…``,
    ``file:spec.yaml``, ``flag:--metadata.version``, ``default``, ``extracted``…)."""

    path: FieldPath
    value: Any
    origin: str


@dataclass(frozen=True)
class Level:
    """The assignments of one precedence level, and its name for error messages."""

    name: str
    assignments: Sequence[Assignment] = field(default_factory=list)


@dataclass
class Merged:
    """The merged data, and the origin of every value: the path of each leaf (a list is one leaf,
    and so is a ``!replace`` subtree) to the origin that set it last."""

    data: dict[str, Any]
    origins: dict[FieldPath, str]


def _is_leaf(value: Any) -> bool:
    return not isinstance(value, Mapping) or isinstance(value, Replace) or not value


def assignments_from_mapping(
    data: Mapping[str, Any], origin: str, *, prefix: FieldPath = ()
) -> list[Assignment]:
    """The leaf assignments of a loaded document: a mapping means the assignments of its entries,
    a list is one leaf, a ``!replace`` mapping is one assignment of its whole subtree, and an empty
    mapping only makes sure the mapping exists."""
    out: list[Assignment] = []
    for key, value in data.items():
        path = (*prefix, str(key))
        if isinstance(value, Mapping) and not isinstance(value, Replace) and value:
            out.extend(assignments_from_mapping(value, origin, prefix=path))
        else:
            out.append(Assignment(path, to_plain(value), origin))
    return out


StringMode = Callable[[FieldPath], str | None]
"""Says how the text of a setting is read: ``"raw"`` (a string field: the text as it is, so ``1.10``
stays ``"1.10"``), ``"nullable"`` (an optional string field: ``null`` is null, anything else raw) or
``None`` (YAML 1.2 flow: a number, a boolean, a list…)."""


def _parse_value(text: str, path: FieldPath, string_mode: StringMode | None, where: str) -> Any:
    """A value given as text (environment variable or flag)."""
    mode = string_mode(path) if string_mode is not None else None
    if mode == "raw":
        return text
    if mode == "nullable":
        return None if text.strip() in ("", "null", "~") else text
    try:
        return to_plain(load_yaml(text, source=where))
    except YamlError:
        raise LevelError([f"{where}: can't read {text!r} as a YAML value"]) from None


def assignments_from_env(
    environ: Mapping[str, str],
    prefix: str,
    *,
    string_mode: StringMode | None = None,
    skip_second: Iterable[str] = (),
) -> list[Assignment]:
    """Assignments from ``<PREFIX>__A__B__0__C=v`` -> ``a.b[0].c = v``.

    Names are lowercased, and an all-digit segment is a list index. ``skip_second`` lists the
    segments that belong to another document (``SPEC``, ``PACKAGE``, ``IMPORTER``) and are not read
    here. Variables are taken in name order, so the result doesn't depend on the environment's.
    """
    marker = f"{prefix}__"
    skip = {name.upper() for name in skip_second}
    out: list[Assignment] = []
    for name in sorted(environ):
        if not name.startswith(marker):
            continue
        segments = name[len(marker) :].split("__")
        if not all(segments) or segments[0].upper() in skip:
            if all(segments):
                continue
            raise LevelError([f"{name}: not a valid setting name (empty segment)"])
        path: FieldPath = tuple(int(seg) if seg.isdigit() else seg.lower() for seg in segments)
        if isinstance(path[0], int):
            raise LevelError([f"{name}: a setting name can't start with an index"])
        out.extend(_expand(path, _parse_value(environ[name], path, string_mode, name), f"env:{name}", name))
    return out


def _expand(path: FieldPath, value: Any, origin: str, where: str) -> list[Assignment]:
    """A mapping given on one variable or flag means its leaf assignments, as in a file."""
    if isinstance(value, Replace):
        raise LevelError([f"{where}: !replace can only be used in a file"])
    if isinstance(value, Mapping) and value:
        return assignments_from_mapping(value, origin, prefix=path)
    return [Assignment(path, value, origin)]


def env_names(environ: Mapping[str, str], prefix: str, *, skip_second: Iterable[str] = ()) -> list[str]:
    """The environment variables under ``prefix`` (``SERVEMI__…``), minus the other documents'."""
    marker = f"{prefix}__"
    skip = {name.upper() for name in skip_second}
    return sorted(
        name
        for name in environ
        if name.startswith(marker) and name[len(marker) :].split("__")[0].upper() not in skip
    )


def assignments_from_flags(
    flags: Sequence[tuple[str, str]],
    *,
    string_mode: StringMode | None = None,
) -> list[Assignment]:
    """Assignments from ``(--a.b-c[0].d, value)`` pairs: kebab-case segments are snake_case fields.

    A segment that already contains ``_`` is refused with the kebab-case flag to use instead.
    """
    out: list[Assignment] = []
    errors: list[str] = []
    for flag, text in flags:
        body = flag.removeprefix("--")
        try:
            raw = parse_path(body)
        except ValueError:
            errors.append(f"{flag}: not a field path")
            continue
        bad = [seg for seg in raw if isinstance(seg, str) and "_" in seg]
        if bad:
            kebab = "--" + format_path(
                tuple(seg.replace("_", "-") if isinstance(seg, str) else seg for seg in raw)
            )
            errors.append(f"unknown flag {flag}: use {kebab}")
            continue
        path = tuple(seg.replace("-", "_") if isinstance(seg, str) else seg for seg in raw)
        try:
            out.extend(_expand(path, _parse_value(text, path, string_mode, flag), f"flag:{flag}", flag))
        except LevelError as error:
            errors.extend(error.errors)
    if errors:
        raise LevelError(errors)
    return out


def check_level(level: Level) -> None:
    """Within one level, two assignments whose paths are equal or one is a prefix of the other fail,
    naming both."""
    items = sorted(level.assignments, key=lambda a: [(isinstance(p, int), str(p)) for p in a.path])
    errors: list[str] = []
    for index, first in enumerate(items):
        for second in items[index + 1 :]:
            shorter, longer = sorted((first.path, second.path), key=len)
            if longer[: len(shorter)] != shorter:
                break  # sorted by path: nothing further down can share this prefix
            relation = "set twice" if len(first.path) == len(second.path) else "overlaps"
            errors.append(
                f"{level.name}: {format_path(first.path)} ({_short(first.origin)}) {relation} "
                f"{format_path(second.path)} ({_short(second.origin)})"
            )
    if errors:
        raise LevelError(errors)


def _short(origin: str) -> str:
    return origin.split(":", 1)[-1] if ":" in origin else origin


def _drop_origins_below(origins: dict[FieldPath, str], path: FieldPath) -> None:
    for key in [key for key in origins if key[: len(path)] == path]:
        del origins[key]


def merge_levels(levels: Sequence[Level]) -> Merged:
    """Merge ``levels`` (lowest first) into one document and record where each value came from.

    Assignments apply in order. A key is created when missing; an index must name an existing
    element (there is no append and no negative index); a mapping path below a value that isn't a
    mapping fails; ``!replace`` replaces the subtree at its path; ``null`` is a plain value.
    """
    for level in levels:
        check_level(level)
    data: dict[str, Any] = {}
    origins: dict[FieldPath, str] = {}
    errors: list[str] = []
    for level in levels:
        for item in level.assignments:
            try:
                _apply(data, origins, item)
            except LevelError as error:
                errors.extend(f"{level.name}: {line}" for line in error.errors)
    if errors:
        raise LevelError(errors)
    return Merged(data, origins)


def _apply(data: dict[str, Any], origins: dict[FieldPath, str], item: Assignment) -> None:
    path = item.path
    shown = format_path(path)
    node: Any = data
    for depth, part in enumerate(path[:-1]):
        node = _step(node, part, path, depth, origins, create=isinstance(path[depth + 1], str))
    last = path[-1]
    value = _plain_copy(item.value)
    if isinstance(last, int):
        _check_index(node, last, path, len(path) - 1)
        node[last] = value
    else:
        if not isinstance(node, dict):
            raise LevelError([f"{shown}: {format_path(path[:-1])} is not a mapping"])
        if isinstance(item.value, dict) and not isinstance(item.value, Replace) and not item.value:
            existing = node.get(last)  # an empty mapping only makes sure that the mapping exists
            if last not in node:
                node[last] = {}
                origins[path] = item.origin
            elif not isinstance(existing, dict):
                where = _short(origins.get(path, "a lower level"))
                raise LevelError([f"{shown}: can't be a mapping, it is {existing!r} (set by {where})"])
            return
        node[last] = value
    _drop_origins_below(origins, path)
    origins[path] = item.origin


def _check_index(node: Any, index: int, path: FieldPath, depth: int) -> None:
    """``path[depth]`` is ``index`` into ``node``, which must be a list that has that element."""
    owner = format_path(path[:depth])
    if not isinstance(node, list):
        raise LevelError([f"{format_path(path)}: {owner} is not a list"])
    if index >= len(node):
        raise LevelError(
            [f"{format_path(path)}: index {index} is beyond the end of {owner} (length {len(node)}); "
             "a list can't be extended by index"]
        )  # fmt: skip


def _step(
    node: Any, part: str | int, path: FieldPath, depth: int, origins: dict[FieldPath, str], *, create: bool
) -> Any:
    """Descend from ``node`` by ``part``; make a missing mapping when ``create``."""
    shown = format_path(path)
    here = format_path(path[: depth + 1])
    if isinstance(part, int):
        _check_index(node, part, path, depth)
        return node[part]
    if not isinstance(node, dict):
        raise LevelError([f"{shown}: {format_path(path[:depth])} is not a mapping"])
    if part not in node:
        if not create:
            raise LevelError([f"{shown}: {here} doesn't exist, so it has no element to index"])
        node[part] = {}
    child = node[part]
    below = path[depth + 1]
    if isinstance(below, str) and not isinstance(child, dict):
        where = _short(origins.get(path[: depth + 1], "a lower level"))
        raise LevelError([f"{shown}: {here} is not a mapping (set by {where})"])
    if isinstance(below, int) and not isinstance(child, list):
        raise LevelError([f"{shown}: {here} is not a list"])
    return child


def _plain_copy(value: Any) -> Any:
    """A deep copy as plain data (a ``Replace`` becomes a ``dict`` once it has been applied)."""
    if isinstance(value, Mapping):
        return {key: _plain_copy(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain_copy(item) for item in value]
    return value


# --- scopes ---------------------------------------------------------------------------------

SCOPES = {
    "spec": ("a spec field", "with a --config file, SERVEMI__SPEC__<FIELD> or a flag"),
    "package": (
        "a package config field",
        "with a --package-config file, SERVEMI__PACKAGE__<FIELD> or a flag",
    ),
    "runtime": (
        "a runtime setting of a generated package",
        "in the package's config.yaml, with <PREFIX>__<SETTING> or a flag of the package's CLI",
    ),
    "servemi": (
        "a ServeMI setting",
        "in ~/.config/servemi/config.yaml or a --config file, with SERVEMI__<SETTING> or a flag",
    ),
    "importer": (
        "an importer setting",
        "in an `importer:` section, with SERVEMI__IMPORTER__<SETTING> or a flag",
    ),
}

#: The first segment of every field path of each scope (a document's top-level keys).
SCOPE_TOP_LEVEL: dict[str, frozenset[str]] = {
    "spec": frozenset(
        {
            "servemi_spec",
            "metadata",
            "environment",
            "artifacts",
            "model",
            "$defs",
            "io",
            "examples",
            "integrity",
        }
    ),
    "package": frozenset({"packager", "package", "target", "archive", "deb", "rest", "integrity"}),
    "runtime": frozenset(
        {"device", "codec", "artifacts_dir", "artifact_sources", "log", "inference_args", "env"}
    ),
    "servemi": frozenset(
        {"log", "specs_dir", "packages_dir", "archive_dir", "cache_dir", "import", "packaging", "env"}
    ),
    "importer": frozenset({"importer"}),
}

#: Leaf names that can only belong to one scope, wherever they are written.
_LEAVES = {
    "runtime": ("device", "codec", "artifacts_dir", "artifact_sources", "host", "port", "model_command"),
    "package": (
        "install_root", "maintainer", "release", "arch", "package_source", "env_prefix", "target", "archive",
    ),
    "servemi": (
        "specs_dir", "packages_dir", "archive_dir", "cache_dir", "keep_failed_workspaces", "keep_failed_runs",
    ),
    "spec": ("dependencies", "devices", "batched", "artifacts", "examples"),
}  # fmt: skip


def scopes_of(path: tuple[str | int, ...], current: str) -> list[str]:
    """The other scopes a path belongs to; empty when it isn't recognisably another scope's."""
    first = path[0] if path and isinstance(path[0], str) else None
    found = [
        scope
        for scope, keys in SCOPE_TOP_LEVEL.items()
        if scope != current and first in keys and first not in SCOPE_TOP_LEVEL[current]
    ]
    if found:
        return found
    leaf = next((seg for seg in reversed(path) if isinstance(seg, str)), None)
    return [scope for scope, leaves in _LEAVES.items() if scope != current and leaf in leaves]


def explain_unknown(path: tuple[str | int, ...], current: str) -> str:
    """Why ``path`` isn't a field of scope ``current``: naming the scope it belongs to, if it is one."""
    others = scopes_of(path, current)
    if not others:
        return "unknown field"
    parts = [f"{SCOPES[scope][0]}, set it {SCOPES[scope][1]}" for scope in others]
    return "unknown field: it is " + "; or ".join(parts)
