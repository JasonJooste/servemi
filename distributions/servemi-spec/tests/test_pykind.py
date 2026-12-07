"""R-FUNC-SPEC-016: the python-kind keyword set and the round-trip invariant.

The generated pydantic model's exported JSON Schema, without titles, equals the stored schema.
"""

import importlib.util
import sys
import textwrap

import pytest

from servemi_spec import load_spec_file
from servemi_spec.pykind import (
    ALLOWED_KEYWORDS,
    annotation_source,
    check_defs,
    check_schema,
    defs_source,
    field_source,
    strip_titles,
)

PRELUDE = textwrap.dedent(
    """\
    from __future__ import annotations

    import datetime
    from typing import Annotated, Literal

    from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, WithJsonSchema

    from servemi_spec.pykind import NonFiniteText


    class _Closed(BaseModel):
        model_config = ConfigDict(extra="forbid", protected_namespaces=())

    """
)


def build_module(tmp_path, name, body):
    path = tmp_path / f"{name}.py"
    path.write_text(PRELUDE + "\n" + body)
    module_spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[name] = module
    try:
        module_spec.loader.exec_module(module)
    finally:
        sys.modules.pop(name, None)
    return module


def python_kind_schemas(spec):
    """Every python-kind schema of a spec, with where it came from."""
    found = {}
    for name, schema in spec.model.inference_args.items():
        found[f"inference_args.{name}"] = schema
    for name, schema in spec.io.parameters.items():
        found[f"parameters.{name}"] = schema
    for section in ("inputs", "outputs"):
        for name, field in getattr(spec.io, section).items():
            if field.kind == "python":
                found[f"{section}.{name}"] = field.schema_
    return found


def test_round_trip_for_every_python_kind_schema_in_the_corpus(valid_path, tmp_path):
    spec = load_spec_file(valid_path)
    schemas = python_kind_schemas(spec)
    lines = [defs_source(spec.defs), "", "", "class Holder(_Closed):"]
    keys = {}
    for index, (where, schema) in enumerate(schemas.items()):
        key = f"f{index}"
        keys[key] = (where, schema)
        lines.append("    " + field_source(key, schema))
    if not keys:
        lines.append("    pass")
    module = build_module(tmp_path, f"holder_{valid_path.stem.replace('-', '_')}", "\n".join(lines))
    exported = strip_titles(module.Holder.model_json_schema())
    for key, (where, schema) in keys.items():
        got = exported["properties"][key]
        assert got == schema, f"{where}:\n stored {schema}\n   got {got}"
    for name, schema in spec.defs.items():
        assert exported["$defs"][name] == schema


SCHEMAS = {
    "bytes": {"type": "string", "contentEncoding": "base64"},
    "datetime": {"type": "string", "format": "date-time"},
    "date": {"type": "string", "format": "date"},
    "time": {"type": "string", "format": "time"},
    "bounded string": {"type": "string", "minLength": 1, "maxLength": 5, "pattern": "^a"},
    "strict bounds": {"type": "number", "exclusiveMinimum": 0, "exclusiveMaximum": 1},
    "int enum": {"enum": [1, 2], "type": "integer"},
    "mixed enum": {"enum": [1, "a"]},
    "bool enum": {"enum": [True, False], "type": "boolean"},
    "const": {"const": "x", "type": "string"},
    "int const": {"const": 3, "type": "integer"},
    "optional": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None},
    "union": {"anyOf": [{"type": "integer"}, {"type": "number"}]},
    "tuple": {
        "type": "array",
        "prefixItems": [{"type": "integer"}, {"type": "string"}],
        "minItems": 2,
        "maxItems": 2,
    },
    "bounded list": {"type": "array", "items": {"type": "integer"}, "minItems": 1, "maxItems": 3},
    "map": {"type": "object", "additionalProperties": {"type": "number"}},
    "map of lists": {
        "type": "object",
        "additionalProperties": {"type": "array", "items": {"type": "string"}},
    },
    "item description": {"type": "array", "items": {"type": "string", "description": "inner"}},
    "default list": {"type": "array", "items": {"type": "integer"}, "default": [1]},
    "default bool": {"type": "boolean", "default": False, "description": "d"},
    "null": {"type": "null"},
}


@pytest.mark.parametrize("name", SCHEMAS)
def test_round_trip_of_each_form(name, tmp_path):
    schema = SCHEMAS[name]
    assert check_schema(schema, defs={}, allow_default=True) == []
    module = build_module(
        tmp_path,
        "form_" + name.replace(" ", "_"),
        "class Holder(_Closed):\n    " + field_source("value", schema),
    )
    got = strip_titles(module.Holder.model_json_schema())["properties"]["value"]
    assert got == schema


def test_record_field_names_that_would_shadow_pydantic_get_an_alias(tmp_path):
    defs = {
        "Odd": {
            "type": "object",
            "properties": {
                "json": {"type": "integer"},
                "class": {"type": "string"},
                "ok": {"type": "integer"},
            },
            "required": ["json", "class", "ok"],
            "additionalProperties": False,
        }
    }
    assert check_defs(defs)[0].path == ("Odd", "properties", "class")  # a keyword is not a property name
    del defs["Odd"]["properties"]["class"]
    defs["Odd"]["required"] = ["json", "ok"]
    assert check_defs(defs) == []
    module = build_module(tmp_path, "odd", defs_source(defs))
    assert strip_titles(module.Odd.model_json_schema()) == defs["Odd"]
    assert module.Odd.model_validate({"json": 1, "ok": 2}).json_ == 1


def test_allowed_keywords_are_exactly_the_design_list():
    assert ALLOWED_KEYWORDS == {
        "type", "properties", "required", "additionalProperties", "items", "prefixItems", "minItems",
        "maxItems", "anyOf", "enum", "const", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum",
        "minLength", "maxLength", "pattern", "format", "contentEncoding", "$ref", "default", "description",
    }  # fmt: skip


@pytest.mark.parametrize(
    "keyword",
    ["oneOf", "allOf", "not", "patternProperties", "multipleOf", "title", "uniqueItems", "if", "examples"],
)
def test_every_other_keyword_is_rejected_naming_it(keyword):
    problems = check_schema({"type": "string", keyword: 1}, defs={}, allow_default=False)
    assert [(p.path, keyword in p.message) for p in problems] == [((keyword,), True)]


def test_strip_titles_leaves_a_property_called_title():
    exported = {
        "title": "M",
        "type": "object",
        "properties": {
            "title": {"title": "Title", "type": "string"},
            "enum": {"type": "string", "title": "X"},
        },
        "$defs": {"A": {"title": "A", "type": "object"}},
        "default": {"title": "kept"},
    }
    assert strip_titles(exported) == {
        "type": "object",
        "properties": {"title": {"type": "string"}, "enum": {"type": "string"}},
        "$defs": {"A": {"type": "object"}},
        "default": {"title": "kept"},
    }


def test_annotation_source_of_a_bare_schema():
    assert annotation_source({"type": "integer", "minimum": 1}) == "Annotated[int, Field(ge=1)]"
    assert annotation_source({"type": "array", "items": {"type": "string"}}) == "list[str]"
    assert annotation_source({"$ref": "#/$defs/A"}) == "A"
