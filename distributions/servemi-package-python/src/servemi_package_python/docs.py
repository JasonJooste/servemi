"""The docstrings of the generated package (R-INT-026, MVP-D-038).

Everything a docstring says is computed here from the spec; the templates only place it. Lines are
wrapped to ``WIDTH`` so a rendered file passes the generated-code checks without a reflow.
"""

from __future__ import annotations

import json
import pprint
import textwrap
from typing import Any

from servemi_spec import Spec
from servemi_spec.models import Column, Dimension, PythonField, TableField, TensorField, is_file_ref

__all__ = ["Docs", "describe_docs", "indent_docstring", "io_docs"]

WIDTH = 92
_BOUNDS = (
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "multipleOf",
    "minLength",
    "maxLength",
    "pattern",
    "format",
    "minItems",
    "maxItems",
    "enum",
    "const",
)
MODEL_CARD = 'See the "Model card" section of the package\'s README for the authors, source and licence.'


class Docs(dict[str, str]):
    """The docstring bodies by name (each ends without a newline, unindented)."""


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _wrap(text: str, indent: str = "", rest: str | None = None) -> list[str]:
    return textwrap.wrap(
        text,
        width=WIDTH,
        initial_indent=indent,
        subsequent_indent=indent if rest is None else rest,
        break_long_words=False,
        break_on_hyphens=False,
    ) or [indent.rstrip()]


def _dimension(dim: Any) -> str:
    return f"{dim.name} ({dim.min}..{dim.max})" if isinstance(dim, Dimension) else str(dim)


def _bounds(schema: dict[str, Any]) -> str:
    return ", ".join(
        f"{key} {json.dumps(schema[key], ensure_ascii=False)}" for key in _BOUNDS if key in schema
    )


def _type_of(schema: dict[str, Any]) -> str:
    if "type" in schema:
        kinds = schema["type"]
        return " or ".join(kinds) if isinstance(kinds, list) else str(kinds)
    if "$ref" in schema:
        return str(schema["$ref"]).rsplit("/", 1)[-1]
    return "any" if "anyOf" not in schema else " or ".join(_type_of(s) for s in schema["anyOf"])


def _column(name: str, column: Column) -> str:
    parts = [column.type, "nullable" if column.nullable else "not null"]
    if column.minimum is not None:
        parts.append(f"minimum {column.minimum}")
    if column.maximum is not None:
        parts.append(f"maximum {column.maximum}")
    if column.enum:
        parts.append("one of " + ", ".join(repr(v) for v in column.enum))
    text = f"column `{name}` ({', '.join(parts)})"
    return text + (f": {_one_line(column.description)}" if column.description else "")


def field_entry(name: str, field: Any) -> list[str]:
    """The lines (unindented) that describe one input or output: name, kind, type, shape, bounds."""
    if isinstance(field, TensorField):
        shape = ", ".join(_dimension(d) for d in field.shape)
        head = f"``{name}`` (tensor, {field.dtype}, shape [{shape}])"
        note = field.description
        lines = _wrap(head + (f": {_one_line(note)}" if note else ""), "- ", "  ")
    elif isinstance(field, TableField):
        note = field.description
        head = f"``{name}`` (table)" + (f": {_one_line(note)}" if note else "")
        lines = _wrap(head, "- ", "  ")
        for column, spec in field.columns.items():
            lines += _wrap(_column(column, spec), "  - ", "    ")
    else:
        assert isinstance(field, PythonField)
        bounds = _bounds(field.schema_)
        detail = ", ".join(x for x in ("python", _type_of(field.schema_), bounds) if x)
        note = field.description or field.schema_.get("description")
        head = f"``{name}`` ({detail})" + (f": {_one_line(note)}" if note else "")
        lines = _wrap(head, "- ", "  ")
    return lines


def parameter_entry(name: str, schema: dict[str, Any]) -> list[str]:
    bounds = _bounds(schema)
    detail = ", ".join(
        x
        for x in (
            "python",
            _type_of(schema),
            bounds,
            f"default {json.dumps(schema['default'], ensure_ascii=False)}" if "default" in schema else "",
        )
        if x
    )
    note = schema.get("description")
    return _wrap(f"``{name}`` ({detail})" + (f": {_one_line(note)}" if note else ""), "- ", "  ")


def _section(title: str, entries: list[list[str]], none: str = "None.") -> list[str]:
    return [title, "", *(line for entry in entries for line in entry)] if entries else [title, "", none]


def _batch_value(field: Any, value: Any) -> Any:
    """One item's wire value as a batch of one."""
    if isinstance(field, TensorField) and isinstance(value, dict) and "shape" in value:
        return {**value, "shape": [1, *value["shape"]], "value": [value.get("value")]}
    return [value]


def _example_data(spec: Spec) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """The first example's inputs and parameters when it has no file reference (else ``None``)."""
    for example in spec.examples:
        inputs = example.request.inputs
        if any(is_file_ref(v) for v in inputs.values()):
            continue
        return inputs, example.request.parameters
    return None


def _call_lines(spec: Spec, module: str, batch: bool) -> list[str]:
    """A doctest of one call. Without an example in the spec it is a template that is skipped."""
    data = _example_data(spec)
    method = "predict_batch" if batch else "predict"
    model, request = ("InputsBatch", "inputs_batch") if batch else ("Inputs", "inputs")
    lines = [
        f">>> from {module} import {model}, Model" + (", Params" if spec.io.parameters else ""),
        ">>> model = Model.from_env()",
    ]
    skip = data is None or (batch and any(isinstance(f, TableField) for f in spec.io.inputs.values()))
    if data is None or skip:
        lines += [
            '>>> text = open("inputs.json").read()  # doctest: +SKIP',
            f">>> {request} = {model}.model_validate_json(text)  # doctest: +SKIP",
            f">>> outputs = model.{method}({request})  # doctest: +SKIP",
        ]
        return lines
    inputs, parameters = data
    if batch:
        inputs = {name: _batch_value(spec.io.inputs[name], value) for name, value in inputs.items()}
    text = json.dumps(inputs, ensure_ascii=False, separators=(", ", ": "))
    literal = pprint.pformat(text, width=WIDTH - 20, compact=True)
    if "\n" in literal:
        body = literal.strip("()").splitlines()
        lines.append(f">>> {request} = {model}.model_validate_json(")
        lines += [f"...     {part.strip()}" for part in body]
        lines.append("... )")
    else:
        lines.append(f">>> {request} = {model}.model_validate_json({literal})")
    if spec.io.parameters:
        if all(isinstance(v, (str, int, float, bool)) or v is None for v in parameters.values()):
            arguments = ", ".join(f"{k}={v!r}" for k, v in parameters.items())
            lines.append(f">>> outputs = model.{method}({request}, Params({arguments}))")
        else:  # a record or a list: its JSON form, since the classes take no dicts (MVP-D-057)
            params = json.dumps(parameters, ensure_ascii=False, separators=(", ", ": "))
            lines.append(f">>> params = Params.model_validate_json({params!r})")
            lines.append(f">>> outputs = model.{method}({request}, params)")
    else:
        lines.append(f">>> outputs = model.{method}({request})")
    lines += [">>> sorted(outputs.model_dump())", repr(sorted(spec.io.outputs))]
    return lines


def _batching(spec: Spec) -> str:
    if spec.io.batched:
        return (
            "Batching: the model takes batches. ``predict_batch`` passes the whole batch to it in one "
            "call and ``predict`` passes a batch of one."
        )
    return "Batching: the model takes one item at a time. ``predict_batch`` calls it once per item."


def io_docs(spec: Spec) -> Docs:
    """The docstring bodies of ``Inputs``, ``InputsBatch``, ``Params``, ``Outputs`` and ``OutputsBatch``."""
    inputs = [field_entry(n, f) for n, f in spec.io.inputs.items()]
    outputs = [field_entry(n, f) for n, f in spec.io.outputs.items()]
    params = [parameter_entry(n, s) for n, s in spec.io.parameters.items()]
    sections_in = _section("Inputs:", inputs)
    sections_out = _section("Outputs:", outputs)
    batching = _wrap(_batching(spec))
    intro = spec.metadata.description.strip().splitlines()
    docs = Docs()
    docs["Inputs"] = "\n".join(
        [f"The inputs of one item to {spec.name}.", "", *intro, "", *sections_in, "", *batching]
    )
    docs["InputsBatch"] = "\n".join(
        [
            f"The inputs of a batch of n items to {spec.name}: every field has the batch size n first.",
            "",
            *intro,
            "",
            *sections_in,
            "",
            *batching,
        ]
    )
    docs["Params"] = "\n".join(
        [
            f"The parameters of a request to {spec.name}; one without a default must be given.",
            "",
            *intro,
            "",
            *_section("Parameters:", params),
            "",
            *batching,
        ]
    )
    docs["Outputs"] = "\n".join(
        [f"The outputs of one item of {spec.name}.", "", *intro, "", *sections_out, "", *batching]
    )
    docs["OutputsBatch"] = "\n".join(
        [f"The outputs of a batch of n items of {spec.name}.", "", *intro, "", *sections_out, "", *batching]
    )
    return docs


def describe_docs(spec: Spec, module: str) -> Docs:
    """The docstring bodies of the ``Model`` class and its ``predict``, ``predict_batch`` and
    ``from_env``. Only the class's points to the README's model card."""
    description = spec.metadata.description.strip()
    inputs = [field_entry(n, f) for n, f in spec.io.inputs.items()]
    outputs = [field_entry(n, f) for n, f in spec.io.outputs.items()]
    params = [parameter_entry(n, s) for n, s in spec.io.parameters.items()]
    intro = description.splitlines()
    sections_in = _section("Inputs:", inputs)
    sections_params = _section("Parameters:", params)
    sections_out = _section("Outputs:", outputs)
    batching = _wrap(_batching(spec))
    docs = Docs()
    docs["Model"] = "\n".join(
        [
            *intro,
            "",
            *_wrap(MODEL_CARD),
            "",
            *sections_in,
            "",
            *sections_params,
            "",
            *sections_out,
            "",
            *batching,
            "",
            "Example:",
            "",
            *_call_lines(spec, module, False),
        ]
    )
    docs["predict"] = "\n".join(
        [
            "Run the model on one item and return its ``Outputs``.",
            "",
            *intro,
            "",
            *sections_in,
            "",
            *sections_params,
            "",
            *batching,
            "",
            "Example:",
            "",
            *_call_lines(spec, module, False),
        ]
    )
    docs["predict_batch"] = "\n".join(
        [
            "Run the model on a batch of n items and return its ``OutputsBatch``.",
            "",
            *intro,
            "",
            *sections_in,
            "",
            *sections_params,
            "",
            *batching,
            "",
            "Example:",
            "",
            *_call_lines(spec, module, True),
        ]
    )
    docs["from_env"] = "\n".join(
        [
            "A ``Model`` configured from the config files and the environment.",
            "",
            *intro,
            "",
            "The config is read from ``/etc/<package>/config.yaml``, the user's config file and the",
            "``<PREFIX>__<SETTING>`` variables; ``fields`` are set above all of them. An unknown",
            "variable is an error.",
            "",
            "Example:",
            "",
            *_call_lines(spec, module, False)[:2],
        ]
    )
    return docs


def indent_docstring(text: str, indent: str, first: bool = True) -> str:
    """``text`` as the inside of a triple-quoted docstring at ``indent`` (escaped, blank lines bare)."""
    escaped = text.replace("\\", "\\\\").replace('"""', '\\"\\"\\"')
    lines = escaped.splitlines()
    out = [lines[0] if first else (indent + lines[0] if lines[0] else "")]
    out += [(indent + line) if line else "" for line in lines[1:]]
    return "\n".join(out)
