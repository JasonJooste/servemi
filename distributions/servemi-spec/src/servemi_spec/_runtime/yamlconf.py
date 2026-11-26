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
"""

from __future__ import annotations

import io
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.constructor import ConstructorError, DuplicateKeyError
from ruamel.yaml.error import YAMLError
from ruamel.yaml.nodes import MappingNode
from ruamel.yaml.representer import RepresenterError
from ruamel.yaml.resolver import VersionedResolver

__all__ = ["Replace", "YamlError", "dump_yaml", "load_yaml", "load_yaml_file", "to_plain"]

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
