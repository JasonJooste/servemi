"""The computed parts of the generated ``_schema.py`` (MVP-V-008, MVP-D-015).

Everything that is computed is computed here; the template only loops. A field of the spec becomes
one attribute of an IO model, its annotation written inline: a tensor or a table is a numpy or
pandas type with ServeMI's check of it (``Tensor``, ``Table``, carrying the spec's ``io.casting``), a
python-kind field is the pydantic annotation of its JSON Schema (:mod:`servemi_spec.pykind`). The
JSON forms are the runtime's codec's, not the IO classes' (MVP-D-057).
"""

from __future__ import annotations

import keyword
import re
from dataclasses import dataclass
from typing import Any

from servemi_package_python import fmt
from servemi_package_python.docs import io_docs
from servemi_spec import Spec, pykind
from servemi_spec.models import Dimension, PythonField, TableField, TensorField

__all__ = ["SchemaContext", "pascal_case", "schema_context"]

lit = pykind._lit


def pascal_case(name: str) -> str:
    """``knn-model`` -> ``KnnModel``."""
    return "".join(part[:1].upper() + part[1:] for part in re.split(r"[-_]", name) if part)


@dataclass(frozen=True)
class SchemaContext:
    defs: str  # the source of the records
    inputs: list[str]
    inputs_batch: list[str]
    parameters: list[str]
    outputs: list[str]
    outputs_batch: list[str]
    paths: list[str]
    inference_args: list[str]
    inference_args_config: list[str]  # the same without ``device``
    # every attribute line carries its own indentation (a wrapped one has several lines)
    has_tensor: bool
    has_table: bool
    has_python: bool
    imports: list[str]  # the import lines, sorted the way ruff's isort sorts them
    docs: dict[str, str]  # the docstring bodies of the IO models (``docs.describe_docs``)


def _attribute(name: str, annotation: str, arguments: dict[str, Any]) -> str:
    """One class attribute; a name that would shadow something of ``BaseModel`` gets an alias."""
    if keyword.iskeyword(name) or name.startswith("_") or name in pykind._SHADOWING:
        arguments = {"alias": name, **arguments}
        name = f"{name}_"
    if not arguments:
        return f"    {name}: {annotation}"
    if set(arguments) == {"default"}:
        return f"    {name}: {annotation} = {lit(arguments['default'])}"
    field = fmt.call("Field", *(f"{key}={lit(value)}" for key, value in arguments.items()))
    return fmt.layout(f"{name}: {annotation} = ", field, 1)


def _dim(dim: Any) -> Any:
    if isinstance(dim, Dimension):
        return fmt.call("Dim", lit(dim.name), str(dim.min), str(dim.max))
    return str(dim)


def _tensor(field: TensorField, batch: bool, casting: str) -> Any:
    """``Annotated[np.ndarray, Tensor(...)]``: ``Tensor`` holds the dtype, shape, casting and checks."""
    dims = fmt.Bracketed("", tuple(_dim(d) for d in field.shape), "(", ")", one_tuple=len(field.shape) == 1)
    arguments: list[Any] = [lit(field.dtype), dims, f"batch={batch}", f"casting={lit(casting)}"]
    if field.description:
        arguments.append(f"description={lit(field.description)}")
    return fmt.subscript("Annotated", "np.ndarray", fmt.call("Tensor", *arguments))


def _table(field: TableField, batch: bool, casting: str) -> Any:
    columns = {
        name: {k: v for k, v in column.model_dump().items() if v is not None}
        for name, column in field.columns.items()
    }
    arguments: list[Any] = [fmt.literal(columns), f"batch={batch}", f"casting={lit(casting)}"]
    if field.description:
        arguments.append(f"description={lit(field.description)}")
    return fmt.subscript("Annotated", "pd.DataFrame", fmt.call("Table", *arguments))


def _io_attributes(fields: dict[str, Any], batch: bool, casting: str) -> list[str]:
    lines = []
    for name, field in fields.items():
        if isinstance(field, (TensorField, TableField)):
            node = (
                _tensor(field, batch, casting)
                if isinstance(field, TensorField)
                else _table(field, batch, casting)
            )
            lines.append(_node_attribute(name, node))
        else:
            assert isinstance(field, PythonField)
            schema = dict(field.schema_)
            if field.description and "description" not in schema:
                schema["description"] = field.description
            if batch:
                annotation = f"list[{pykind.annotation_source(schema, _top=False)}]"
                lines.append(_attribute(name, annotation, {}))
            else:
                lines.append(_python_attribute(name, schema))
    return lines


def _node_attribute(name: str, node: Any) -> str:
    """A tensor or table attribute, its annotation inline and laid out as ``ruff format`` would."""
    if keyword.iskeyword(name) or name.startswith("_") or name in pykind._SHADOWING:
        return fmt.layout(f"{name}_: ", node, 1, suffix=f" = Field(alias={lit(name)})")
    return fmt.layout(f"{name}: ", node, 1)


def _python_attribute(name: str, schema: dict[str, Any]) -> str:
    arguments = {k: schema[k] for k in ("default", "description") if k in schema}
    return _attribute(name, pykind.annotation_source(schema), arguments)


_TYPING = ("Annotated", "Any", "Literal")
_BYTES = 'Annotated[bytes, WithJsonSchema({"type": "string", "contentEncoding": "base64"})]'
_PYDANTIC = ("AwareDatetime", "BaseModel", "ConfigDict", "Field", "WithJsonSchema")


def _imports(
    body: str, tensor: bool, table: bool, wire_bytes: bool = False, records: bool = False
) -> list[str]:
    """The import block: only what the generated text uses (``ruff check`` flags the rest)."""

    def used(name: str) -> bool:
        return re.search(rf"\b{name}\b", body.replace(_BYTES, "Base64Bytes")) is not None

    # records may refer to each other in any order, and to themselves
    lines = ["from __future__ import annotations", ""] if records else []
    standard = []
    if used("datetime") and re.search(r"\bdatetime\.", body):
        standard.append("import datetime")
    if used("Path"):
        standard.append("from pathlib import Path")
    typing_names = [n for n in _TYPING if used(n)]
    if typing_names:
        standard.append(f"from typing import {', '.join(typing_names)}")
    lines += standard + ([""] if standard else [])
    third = []
    if tensor:
        third += ["import numpy as np"]
    if table:
        third.append("import pandas as pd")
    third.append(f"from pydantic import {', '.join(n for n in _PYDANTIC if used(n))}")
    runtime = []
    if wire_bytes:
        runtime.append("Base64Bytes")
    if used("NonFiniteText"):
        runtime.append("NonFiniteText")
    if tensor:
        runtime += ["Dim", "Tensor"] if used("Dim") else ["Tensor"]
    if table:
        runtime.append("Table")
    if runtime:  # sorted the way ruff's isort does: classes (CamelCase) by name
        third.append(f"from servemi_inference_runtime import {', '.join(sorted(runtime))}")
    lines += _sort_third_party(third) + [""]
    while lines[-1] == "":
        lines.pop()
    return lines


def _sort_third_party(lines: list[str]) -> list[str]:
    """``import x`` lines first, then ``from x import …`` ones, each by module (isort's default)."""
    plain = sorted(line for line in lines if line.startswith("import "))
    froms = sorted((line for line in lines if line.startswith("from ")), key=lambda text: text.split()[1])
    return plain + froms


def schema_context(spec: Spec) -> SchemaContext:
    fields = [*spec.io.inputs.values(), *spec.io.outputs.values()]
    casting = spec.io.casting
    inputs = _io_attributes(spec.io.inputs, False, casting)
    inputs_batch = _io_attributes(spec.io.inputs, True, casting)
    outputs = _io_attributes(spec.io.outputs, False, casting)
    outputs_batch = _io_attributes(spec.io.outputs, True, casting)
    defs = pykind.defs_source(spec.defs, base="_Closed") if spec.defs else ""
    parameters = [_python_attribute(n, s) for n, s in spec.io.parameters.items()]
    body = "\n".join(
        [defs, *inputs, *inputs_batch, *parameters, *outputs, *outputs_batch]
        + [f"{n}: Path" for n in spec.artifacts]
        + [_python_attribute(n, s) for n, s in spec.model.inference_args.items()]
        + ["Field Literal BaseModel ConfigDict"]  # the fixed part of the template
    )
    tensor = any(isinstance(f, TensorField) for f in fields)
    table = any(isinstance(f, TableField) for f in fields)
    wire_bytes = _BYTES in body

    def wired(text: str) -> str:
        return text.replace(_BYTES, "Base64Bytes")

    if wire_bytes:
        defs = wired(defs)
        parameters = [wired(x) for x in parameters]
        inputs = [wired(x) for x in inputs]
        inputs_batch = [wired(x) for x in inputs_batch]
        outputs = [wired(x) for x in outputs]
        outputs_batch = [wired(x) for x in outputs_batch]
    return SchemaContext(
        imports=_imports(body, tensor, table, wire_bytes, records=bool(spec.defs)),
        docs=dict(io_docs(spec)),
        defs=defs,
        inputs=inputs,
        inputs_batch=inputs_batch,
        parameters=parameters,
        outputs=outputs,
        outputs_batch=outputs_batch,
        paths=[f"    {name}: Path" for name in spec.artifacts],
        inference_args=[_python_attribute(n, s) for n, s in spec.model.inference_args.items()],
        inference_args_config=[
            _python_attribute(n, s) for n, s in spec.model.inference_args.items() if n != "device"
        ],
        has_tensor=any(isinstance(f, TensorField) for f in fields),
        has_table=any(isinstance(f, TableField) for f in fields),
        has_python=any(isinstance(f, PythonField) for f in fields) or bool(spec.defs),
    )
