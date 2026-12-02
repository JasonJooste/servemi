"""The python kind: a restricted JSON Schema subset (MVP-D-004, R-FUNC-SPEC-016).

A python-kind schema is the form pydantic's ``model_json_schema()`` exports for the types the
subset covers, without ``title``. This module

* checks a schema against the subset (:func:`check_schema`),
* maps it onto exact pydantic annotations as source text (:func:`annotation_source`,
  :func:`defs_source`), which the packagers put in the generated ``_schema.py``, and
* removes ``title`` keys from an exported schema (:func:`strip_titles`) so that the round-trip
  invariant (the generated model's schema equals the stored one) can be tested.
"""

from __future__ import annotations

import json
import keyword
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from servemi_spec.errors import field_path
from servemi_spec.names import DESCRIPTION_MAX, RECORD_NAME

Loc = tuple[str | int, ...]

__all__ = [
    "ALLOWED_KEYWORDS",
    "NonFiniteText",
    "SchemaProblem",
    "annotation_source",
    "check_defs",
    "check_schema",
    "field_source",
    "defs_source",
    "ref_name",
    "strip_titles",
]

ALLOWED_KEYWORDS = frozenset(
    {
        "type",
        "properties",
        "required",
        "additionalProperties",
        "items",
        "prefixItems",
        "minItems",
        "maxItems",
        "anyOf",
        "enum",
        "const",
        "minimum",
        "maximum",
        "exclusiveMinimum",
        "exclusiveMaximum",
        "minLength",
        "maxLength",
        "pattern",
        "format",
        "contentEncoding",
        "$ref",
        "default",
        "description",
    }
)
TYPES = ("string", "integer", "number", "boolean", "null", "array", "object")
FORMATS = ("date-time", "date", "time")
_NUMERIC = ("minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum")
_STRING = ("minLength", "maxLength", "pattern", "format", "contentEncoding")
_ARRAY = ("items", "prefixItems", "minItems", "maxItems")
_OBJECT = ("properties", "required", "additionalProperties")
_REF = re.compile(r"^#/\$defs/([A-Za-z][A-Za-z0-9_]*)$")
_PROPERTY_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
MAX_DEPTH = 24


@dataclass(frozen=True)
class SchemaProblem:
    """One problem in a schema: ``path`` is relative to the schema, ``message`` says what."""

    path: Loc
    message: str

    def __str__(self) -> str:
        return f"{field_path(self.path)}: {self.message}" if self.path else self.message


def ref_name(ref: str) -> str:
    match = _REF.match(ref)
    if match is None:
        raise ValueError(f"$ref must be '#/$defs/<Name>' (got {ref!r})")
    return match.group(1)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _join(path: Loc, *parts: str | int) -> Loc:
    return (*path, *parts)


def check_schema(
    schema: Any,
    *,
    defs: Mapping[str, Any],
    allow_default: bool,
    allow_record: bool = False,
    _path: Loc = (),
    _depth: int = 0,
) -> list[SchemaProblem]:
    """Problems of ``schema`` against the subset; empty when it is valid.

    ``defs`` are the spec's named records (only their names matter here). ``allow_default`` says
    whether the schema's own ``default`` is allowed: on a parameter, an inference arg or a record
    property, not inside another schema. ``allow_record`` is true only for an entry of ``$defs``:
    a record is a named type, so it can't appear anywhere else.
    """
    problems: list[SchemaProblem] = []

    def add(path: Loc, message: str) -> None:
        problems.append(SchemaProblem(path, message))

    if _depth > MAX_DEPTH:
        add(_path, f"schema is nested deeper than {MAX_DEPTH} levels")
        return problems
    if not isinstance(schema, Mapping):
        add(_path, f"a schema must be a mapping (got {type(schema).__name__})")
        return problems

    for key in schema:
        if key not in ALLOWED_KEYWORDS:
            if key == "kind":
                add(
                    _join(_path, key),
                    "tensors and tables can't be nested in a python-kind schema or used as a parameter",
                )
            elif key == "$defs":
                add(
                    _join(_path, key),
                    "keyword '$defs' is not allowed here; named records go in the spec's $defs",
                )
            else:
                add(_join(_path, key), f"keyword '{key}' is not allowed in a python-kind schema")
    known = {key: value for key, value in schema.items() if key in ALLOWED_KEYWORDS}
    if problems:
        return problems

    def sub(parts: tuple[str | int, ...], value: Any, *, default_ok: bool = False) -> None:
        problems.extend(
            check_schema(
                value,
                defs=defs,
                allow_default=default_ok,
                _path=_join(_path, *parts),
                _depth=_depth + 1,
            )
        )

    if "default" in known and not allow_default:
        add(
            _join(_path, "default"),
            "'default' is only allowed on a record property, a parameter or an inference arg",
        )
    if "description" in known:
        description = known["description"]
        if not isinstance(description, str):
            add(_join(_path, "description"), "must be a string")
        elif len(description) > DESCRIPTION_MAX:
            add(_join(_path, "description"), f"too long (expected at most {DESCRIPTION_MAX} characters)")

    # What the schema is: exactly one head.
    heads = [key for key in ("$ref", "anyOf", "type", "enum", "const") if key in known]
    if "$ref" in known:
        extra = [key for key in known if key not in ("$ref", "default", "description")]
        if extra:
            add(_join(_path, extra[0]), "next to '$ref' only 'default' and 'description' are allowed")
        ref = known["$ref"]
        if not isinstance(ref, str) or not _REF.match(ref):
            add(_join(_path, "$ref"), f"must be '#/$defs/<Name>' (got {ref!r})")
        elif ref_name(ref) not in defs:
            add(_join(_path, "$ref"), f"unknown record '{ref_name(ref)}' (expected one of the spec's $defs)")
        return problems
    if "anyOf" in known:
        extra = [key for key in known if key not in ("anyOf", "default", "description")]
        if extra:
            add(_join(_path, extra[0]), "next to 'anyOf' only 'default' and 'description' are allowed")
        members = known["anyOf"]
        if not isinstance(members, list) or len(members) < 2:
            add(_join(_path, "anyOf"), "must be a list of at least two schemas")
        else:
            for index, member in enumerate(members):
                sub(("anyOf", index), member)
        return problems
    if not heads:
        add(_path, "a schema needs one of 'type', 'enum', 'const', 'anyOf' or '$ref'")
        return problems

    schema_type = known.get("type")
    if "type" in known and schema_type not in TYPES:
        add(_join(_path, "type"), f"must be one of {', '.join(TYPES)} (got {schema_type!r})")
        return problems

    def needs(keywords: tuple[str, ...], allowed_types: tuple[str, ...]) -> None:
        for keyword_ in keywords:
            if keyword_ in known and schema_type not in allowed_types:
                add(
                    _join(_path, keyword_),
                    f"keyword '{keyword_}' needs type {' or '.join(allowed_types)}",
                )

    needs(_NUMERIC, ("integer", "number"))
    needs(_STRING, ("string",))
    needs(_ARRAY, ("array",))
    needs(_OBJECT, ("object",))

    for keyword_ in _NUMERIC:
        if keyword_ in known and not _is_number(known[keyword_]):
            add(_join(_path, keyword_), "must be a number")
    if (
        _is_number(known.get("minimum"))
        and _is_number(known.get("maximum"))
        and known["minimum"] > known["maximum"]
    ):
        add(_join(_path, "minimum"), "is greater than 'maximum'")
    for low, high in (("minLength", "maxLength"), ("minItems", "maxItems")):
        for keyword_ in (low, high):
            if keyword_ in known and (not _is_int(known[keyword_]) or known[keyword_] < 0):
                add(_join(_path, keyword_), "must be an integer of at least 0")
        if _is_int(known.get(low)) and _is_int(known.get(high)) and known[low] > known[high]:
            add(_join(_path, low), f"is greater than '{high}'")
    if "pattern" in known:
        try:
            re.compile(known["pattern"])
        except (re.error, TypeError) as error:
            add(_join(_path, "pattern"), f"is not a valid regular expression ({error})")
    if "format" in known and known["format"] not in FORMATS:
        add(_join(_path, "format"), f"must be one of {', '.join(FORMATS)} (got {known['format']!r})")
    if "contentEncoding" in known and known["contentEncoding"] != "base64":
        add(_join(_path, "contentEncoding"), "must be 'base64'")
    if "format" in known and "contentEncoding" in known:
        add(_join(_path, "format"), "can't be combined with 'contentEncoding'")

    for keyword_ in ("enum", "const"):
        if keyword_ in known:
            values = known[keyword_] if keyword_ == "enum" else [known[keyword_]]
            if keyword_ == "enum" and (not isinstance(values, list) or not values):
                add(_join(_path, keyword_), "must be a non-empty list")
                continue
            for value in values:
                if not (isinstance(value, str) or isinstance(value, bool) or _is_int(value)):
                    add(_join(_path, keyword_), "values must be strings, integers or booleans")
                    break
                if schema_type is not None and not _fits(value, schema_type):
                    add(_join(_path, keyword_), f"value {value!r} doesn't fit type {schema_type}")
                    break
            if keyword_ == "enum" and isinstance(values, list):
                if len({json.dumps(value) for value in values}) != len(values):
                    add(_join(_path, keyword_), "values must be unique")

    if schema_type == "array":
        if "items" in known and "prefixItems" in known:
            add(_join(_path, "items"), "can't be combined with 'prefixItems'")
        elif "items" in known:
            sub(("items",), known["items"])
        elif "prefixItems" in known:
            prefix = known["prefixItems"]
            if not isinstance(prefix, list) or not prefix:
                add(_join(_path, "prefixItems"), "must be a non-empty list of schemas")
            else:
                for index, member in enumerate(prefix):
                    sub(("prefixItems", index), member)
                if known.get("minItems") != len(prefix) or known.get("maxItems") != len(prefix):
                    add(
                        _join(_path, "prefixItems"),
                        f"a tuple needs 'minItems' and 'maxItems' equal to {len(prefix)}",
                    )
        else:
            add(_path, "an array needs 'items' or 'prefixItems'")
    elif schema_type == "object":
        has_properties = "properties" in known
        additional = known.get("additionalProperties", None)
        if has_properties and not allow_record:
            add(
                _join(_path, "properties"),
                "a record is a named type: put it under $defs and refer to it with $ref",
            )
        elif has_properties:
            properties = known["properties"]
            if additional is not False:
                add(
                    _join(_path, "additionalProperties"),
                    "a record needs 'additionalProperties: false'",
                )
            if not isinstance(properties, Mapping):
                add(_join(_path, "properties"), "must be a mapping of name to schema")
            else:
                for name, value in properties.items():
                    if not isinstance(name, str) or not _PROPERTY_NAME.match(name) or keyword.iskeyword(name):
                        add(
                            _join(_path, "properties", name),
                            f"property name {name!r} must be letters, digits and underscores, "
                            "starting with a letter, and not a Python keyword",
                        )
                    sub(("properties", name), value, default_ok=True)
            required = known.get("required", [])
            if not isinstance(required, list) or not all(isinstance(item, str) for item in required):
                add(_join(_path, "required"), "must be a list of property names")
            elif isinstance(properties, Mapping):
                for item in required:
                    if item not in properties:
                        add(_join(_path, "required"), f"'{item}' is not a property")
                if len(set(required)) != len(required):
                    add(_join(_path, "required"), "names must be unique")
                # As pydantic exports them: a property is either required or has a default.
                for name, value in properties.items():
                    has_default = isinstance(value, Mapping) and "default" in value
                    if name in required and has_default:
                        add(_join(_path, "properties", name), "has a default, so it can't be in 'required'")
                    elif name not in required and not has_default:
                        add(
                            _join(_path, "properties", name),
                            "is not in 'required', so it needs a 'default'",
                        )
        else:
            if "required" in known:
                add(_join(_path, "required"), "a map has no 'required'")
            if additional is True or additional is None or additional is False:
                add(
                    _join(_path, "additionalProperties"),
                    "an object needs 'properties' with 'additionalProperties: false' (a record) "
                    "or 'additionalProperties: <schema>' (a map)",
                )
            else:
                sub(("additionalProperties",), additional)
    return problems


def _fits(value: Any, schema_type: str) -> bool:
    if schema_type == "string":
        return isinstance(value, str)
    if schema_type == "integer":
        return _is_int(value)
    if schema_type == "number":
        return _is_number(value)
    if schema_type == "boolean":
        return isinstance(value, bool)
    return False


def check_defs(defs: Mapping[str, Any]) -> list[SchemaProblem]:
    """Problems of the spec's ``$defs``: every entry is a record, named like a class."""
    problems: list[SchemaProblem] = []
    for name, schema in defs.items():
        if not isinstance(name, str) or not RECORD_NAME.match(name) or keyword.iskeyword(name):
            problems.append(
                SchemaProblem(
                    (str(name),),
                    "a record name must be letters, digits and underscores, starting with a letter",
                )
            )
            continue
        found = check_schema(schema, defs=defs, allow_default=False, allow_record=True, _path=(name,))
        problems.extend(found)
        if not found and not (isinstance(schema, Mapping) and "properties" in schema):
            problems.append(
                SchemaProblem((name,), "a named type must be a record (an object with 'properties')")
            )
    return problems


# --- annotations ---------------------------------------------------------------------------


def _lit(value: Any) -> str:
    """A Python literal in the form ``ruff format`` writes: double quotes unless the text has some."""
    if isinstance(value, str):
        text = repr(value)
        if text[0] == "'" and '"' not in value:
            return '"' + text[1:-1].replace("\\'", "'") + '"'
        return text
    if isinstance(value, list):
        return "[" + ", ".join(_lit(item) for item in value) + "]"
    if isinstance(value, tuple):
        return "(" + ", ".join(_lit(item) for item in value) + ("," if len(value) == 1 else "") + ")"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{_lit(k)}: {_lit(v)}" for k, v in value.items()) + "}"
    return repr(value)


def _field_call(arguments: dict[str, Any]) -> str:
    return "Field(" + ", ".join(f"{key}={_lit(value)}" for key, value in arguments.items()) + ")"


def annotation_source(schema: Mapping[str, Any], *, _top: bool = True) -> str:
    """The pydantic annotation of a checked schema, as source text.

    ``description`` and ``default`` of the schema itself are not part of the annotation: they belong
    to the field that holds it (see :func:`field_source`), except inside lists, tuples, maps and
    unions, where a ``description`` is kept in ``Annotated``.
    """
    base, constraints = _base(schema)
    if not _top and "description" in schema:
        constraints["description"] = schema["description"]
    if base == "float":  # JSON reads "NaN", "Infinity" and "-Infinity" (NonFiniteText)
        if constraints:
            return f"Annotated[float, {_field_call(constraints)}, NonFiniteText()]"
        return "Annotated[float, NonFiniteText()]"
    if constraints:
        return f"Annotated[{base}, {_field_call(constraints)}]"
    return base


def _base(schema: Mapping[str, Any]) -> tuple[str, dict[str, Any]]:
    constraints: dict[str, Any] = {}
    if "$ref" in schema:
        return ref_name(schema["$ref"]), constraints
    if "anyOf" in schema:
        return " | ".join(annotation_source(member, _top=False) for member in schema["anyOf"]), constraints
    if "const" in schema:
        return f"Literal[{_lit(schema['const'])}]", constraints
    if "enum" in schema:
        return "Literal[" + ", ".join(_lit(value) for value in schema["enum"]) + "]", constraints
    schema_type = schema["type"]
    if schema_type == "string":
        if schema.get("contentEncoding") == "base64":
            return (
                'Annotated[bytes, WithJsonSchema({"type": "string", "contentEncoding": "base64"})]',
                constraints,
            )
        fmt = schema.get("format")
        if fmt == "date-time":
            return "AwareDatetime", constraints
        if fmt == "date":
            return "datetime.date", constraints
        if fmt == "time":
            return "datetime.time", constraints
        for source, target in (
            ("minLength", "min_length"),
            ("maxLength", "max_length"),
            ("pattern", "pattern"),
        ):
            if source in schema:
                constraints[target] = schema[source]
        return "str", constraints
    if schema_type in ("integer", "number"):
        for source, target in (
            ("minimum", "ge"),
            ("maximum", "le"),
            ("exclusiveMinimum", "gt"),
            ("exclusiveMaximum", "lt"),
        ):
            if source in schema:
                constraints[target] = schema[source]
        if schema_type == "integer":
            return "int", constraints
        return "float", constraints
    if schema_type == "boolean":
        return "bool", constraints
    if schema_type == "null":
        return "None", constraints
    if schema_type == "array":
        for source, target in (("minItems", "min_length"), ("maxItems", "max_length")):
            if source in schema and "prefixItems" not in schema:
                constraints[target] = schema[source]
        if "prefixItems" in schema:
            members = ", ".join(annotation_source(member, _top=False) for member in schema["prefixItems"])
            return f"tuple[{members}]", constraints
        return f"list[{annotation_source(schema['items'], _top=False)}]", constraints
    if schema_type == "object":
        return f"dict[str, {annotation_source(schema['additionalProperties'], _top=False)}]", constraints
    raise ValueError(f"cannot map schema {schema!r}")  # unreachable for a checked schema


def field_source(name: str, schema: Mapping[str, Any]) -> str:
    """One class attribute: ``name: annotation = Field(...)`` for a record property or parameter."""
    arguments: dict[str, Any] = {}
    if "default" in schema:
        arguments["default"] = schema["default"]
    if "description" in schema:
        arguments["description"] = schema["description"]
    annotation = annotation_source(schema)
    if keyword.iskeyword(name) or name.startswith("_") or name in _SHADOWING:
        arguments["alias"] = name
        name = f"{name}_"
    if not arguments:
        return f"{name}: {annotation}"
    if set(arguments) == {"default"}:
        return f"{name}: {annotation} = {_lit(arguments['default'])}"
    return f"{name}: {annotation} = {_field_call(arguments)}"


# Names that would shadow something on pydantic.BaseModel: given an alias and a trailing underscore.
_SHADOWING = frozenset(
    {"json", "dict", "copy", "schema", "construct", "validate", "parse_obj", "parse_raw", "fields"}
)


def defs_source(defs: Mapping[str, Mapping[str, Any]], *, base: str = "_Closed") -> str:
    """Source of one class per record in ``defs``, in the order given.

    The module that holds them starts with ``from __future__ import annotations``, so that records
    can refer to each other and to themselves in any order.
    """
    blocks: list[str] = []
    for name, schema in defs.items():
        lines = [f"class {name}({base}):"]
        if "description" in schema:
            text = schema["description"].replace("\\", "\\\\").replace('"', '\\"')
            lines.append(f'    """{text}"""')
            if schema["properties"]:
                lines.append("")  # ruff format puts a blank line between a class docstring and its body
        for prop, prop_schema in schema["properties"].items():
            lines.append("    " + field_source(prop, prop_schema))
        if not schema["properties"] and "description" not in schema:
            lines.append("    pass")
        blocks.append("\n".join(lines))
    return "\n\n\n".join(blocks)


def strip_titles(schema: Any) -> Any:
    """A copy of an exported JSON Schema without ``title`` keywords.

    A property *named* ``title`` is not a keyword and stays: only the values of ``properties`` and
    ``$defs`` are descended into as schemas.
    """
    if isinstance(schema, list):
        return [strip_titles(item) for item in schema]
    if not isinstance(schema, dict):
        return schema
    result: dict[str, Any] = {}
    for key, value in schema.items():
        if key == "title" and isinstance(value, str):
            continue
        if key in ("properties", "$defs") and isinstance(value, dict):
            result[key] = {name: strip_titles(item) for name, item in value.items()}
        elif key in ("enum", "const", "default", "examples"):
            result[key] = value
        else:
            result[key] = strip_titles(value)
    return result


class NonFiniteText:
    """Metadata of every python-kind ``float``: in JSON it also reads the texts ``"NaN"``,
    ``"Infinity"`` and ``"-Infinity"``, the wire format's non-finite floats (MVP-V-012), so a model
    whose IO is strict (MVP-D-057) still reads them; in Python it is a plain ``float``. It sits after
    any ``Field`` constraints, which then apply to the float itself."""

    _TEXT = {"NaN": float("nan"), "Infinity": float("inf"), "-Infinity": float("-inf")}

    def __get_pydantic_core_schema__(self, source: Any, handler: Any) -> Any:
        from pydantic_core import PydanticCustomError, core_schema

        inner = handler(source)

        def from_text(value: Any) -> Any:
            if isinstance(value, str):
                if value in self._TEXT:
                    return self._TEXT[value]
                raise PydanticCustomError("float_type", "Input should be a valid number")
            return value

        return core_schema.json_or_python_schema(
            json_schema=core_schema.no_info_before_validator_function(from_text, inner),
            python_schema=inner,
        )
