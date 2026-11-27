"""The computed parts of the generated ``_schema.py`` (MVP-V-008, MVP-D-015).

Everything that is computed is computed here; the template only loops. A field of the spec becomes
one attribute of an IO model: a tensor or a table is a numpy or pandas type wrapped with ServeMI's
wire adapter (``WireTensor``, ``WireTable``), a python-kind field is the pydantic annotation of its
JSON Schema (:mod:`servemi_spec.pykind`).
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

_NUMPY = {"bool": "np.bool_"}
lit = pykind._lit


def pascal_case(name: str) -> str:
    """``knn-model`` -> ``KnnModel``."""
    return "".join(part[:1].upper() + part[1:] for part in re.split(r"[-_]", name) if part)


@dataclass(frozen=True)
class SchemaContext:
    defs: str  # the source of the records
    aliases: list[str]  # module-level aliases of the tensor and table types, in order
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


def _tensor(field: TensorField, batch: bool, shape_alias: str) -> Any:
    dtype = _NUMPY.get(field.dtype, f"np.{field.dtype}")
    dims = fmt.Bracketed("", tuple(_dim(d) for d in field.shape), "(", ")", one_tuple=len(field.shape) == 1)
    arguments: list[Any] = [lit(field.dtype), dims, f"batch={batch}"]
    if field.description:
        arguments.append(f"description={lit(field.description)}")
    array = fmt.subscript("NDArray", shape_alias, dtype)
    return fmt.subscript("Annotated", array, fmt.call("WireTensor", *arguments))


def _table(field: TableField, batch: bool) -> Any:
    columns = {
        name: {k: v for k, v in column.model_dump().items() if v is not None}
        for name, column in field.columns.items()
    }
    arguments: list[Any] = [fmt.literal(columns), f"batch={batch}"]
    if field.description:
        arguments.append(f"description={lit(field.description)}")
    return fmt.subscript("Annotated", "pd.DataFrame", fmt.call("WireTable", *arguments))


def _io_attributes(model: str, fields: dict[str, Any], batch: bool, aliases: list[str]) -> list[str]:
    lines = []
    for name, field in fields.items():
        if isinstance(field, (TensorField, TableField)):
            alias = f"_{model}{pascal_case(name)}"
            if isinstance(field, TensorField):
                # the shape string stays outside ``Annotated``: pyflakes reads it there as a forward reference
                shape = [
                    *(["*"] if batch else []),
                    *("*" if isinstance(d, Dimension) else str(d) for d in field.shape),
                ]
                # numpydantic has no zero-dimension shape: a scalar tensor is any array here, and
                # ``WireTensor`` checks its rank
                aliases.append(f"{alias}Shape = " + (f"Shape[{lit(', '.join(shape))}]" if shape else "Any"))
                node = _tensor(field, batch, f"{alias}Shape")
            else:
                node = _table(field, batch)
            aliases.append(fmt.layout(f"{alias} = ", node, 0))
            lines.append(_attribute(name, alias, {}))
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


def _python_attribute(name: str, schema: dict[str, Any]) -> str:
    arguments = {k: schema[k] for k in ("default", "description") if k in schema}
    return _attribute(name, pykind.annotation_source(schema), arguments)


_TYPING = ("Annotated", "Any", "Literal")
_BYTES = 'Annotated[bytes, WithJsonSchema({"type": "string", "contentEncoding": "base64"})]'
_PYDANTIC = ("AwareDatetime", "BaseModel", "ConfigDict", "Field", "WithJsonSchema")


def _imports(body: str, tensor: bool, table: bool, wire_bytes: bool = False) -> list[str]:
    """The import block: only what the generated text uses (``ruff check`` flags the rest)."""

    def used(name: str) -> bool:
        return re.search(rf"\b{name}\b", body.replace(_BYTES, "Base64Bytes")) is not None

    lines = ["from __future__ import annotations", ""]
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
        third += ["import numpy as np", "from numpydantic import NDArray, Shape"]
    if table:
        third.append("import pandas as pd")
    third.append(f"from pydantic import {', '.join(n for n in _PYDANTIC if used(n))}")
    lines += _sort_third_party(third) + [""]
    local = []
    if wire_bytes:
        local.append("from ._wire import Base64Bytes")
    if tensor:
        names = ["Dim", "WireTensor"] if used("Dim") else ["WireTensor"]
        local.append(f"from ._wire_tensor import {', '.join(names)}")
    if table:
        local.append("from ._wire_table import WireTable")
    lines += sorted(local)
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
    aliases: list[str] = []
    inputs = _io_attributes("Inputs", spec.io.inputs, False, aliases)
    inputs_batch = _io_attributes("InputsBatch", spec.io.inputs, True, aliases)
    outputs = _io_attributes("Outputs", spec.io.outputs, False, aliases)
    outputs_batch = _io_attributes("OutputsBatch", spec.io.outputs, True, aliases)
    defs = pykind.defs_source(spec.defs, base="_Closed") if spec.defs else ""
    parameters = [_python_attribute(n, s) for n, s in spec.io.parameters.items()]
    body = "\n".join(
        [defs, *aliases, *inputs, *inputs_batch, *parameters, *outputs, *outputs_batch]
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
        imports=_imports(body, tensor, table, wire_bytes),
        docs=dict(io_docs(spec)),
        defs=defs,
        aliases=aliases,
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
