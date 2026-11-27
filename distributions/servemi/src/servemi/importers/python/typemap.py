"""Annotations to spec fields, read statically (MVP-D-010).

griffe (static mode only: nothing is imported) resolves names across modules, aliases, re-exports,
inheritance and module-level constants. ServeMI's whitelist gives the annotations meaning. Two kinds
of problem are kept apart:

* :class:`Unreadable`: the annotation can't be read without running the code (a missing annotation, a
  name that doesn't resolve, a computed bound). The field becomes a *gap*, filled from config.
* :class:`Unrepresentable`: it resolves to something the spec can't express. Import fails, naming
  the file and line.
"""

from __future__ import annotations

import ast
import builtins
import inspect
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import griffe

__all__ = ["FieldInfo", "TypeMapper", "Unreadable", "Unrepresentable"]


class Unreadable(Exception):
    """The annotation can't be read statically: a gap, with this reason."""


class Unrepresentable(Exception):
    """The annotation can't be a spec field: import fails with this message."""


_TYPING = {
    "typing_extensions.": "typing.",
    "types.": "types.",
}
_SCALARS = {
    "int": {"type": "integer"},
    "float": {"type": "number"},
    "str": {"type": "string"},
    "bool": {"type": "boolean"},
    "bytes": {"type": "string", "contentEncoding": "base64"},
    "datetime.datetime": {"type": "string", "format": "date-time"},
    "datetime.date": {"type": "string", "format": "date"},
    "datetime.time": {"type": "string", "format": "time"},
}
_FIELD = {"pydantic.Field", "pydantic.fields.Field"}
_BASEMODEL = {"pydantic.BaseModel", "pydantic.main.BaseModel"}
_VALIDATORS = {
    "field_validator",
    "model_validator",
    "validator",
    "root_validator",
    "field_serializer",
    "model_serializer",
    "computed_field",
}
_NDARRAY = {"numpydantic.NDArray", "numpydantic.ndarray.NDArray"}
_SHAPE = {"numpydantic.Shape", "numpydantic.shape.Shape"}
_INT = {"int", "builtins.int"}
_LITERAL = {"typing.Literal", "typing_extensions.Literal"}
_DATAFRAME = {"pandera.typing.DataFrame", "pandera.typing.pandas.DataFrame"}
_SERIES = {"pandera.typing.Series", "pandera.typing.pandas.Series"}
_PANDERA_MODELS = {
    "pandera.DataFrameModel",
    "pandera.SchemaModel",
    "pandera.api.pandas.model.DataFrameModel",
    "pandera.pandas.DataFrameModel",
}
_PANDERA_FIELD = {"pandera.Field", "pandera.pandas.Field", "pandera.api.dataframe.model_components.Field"}
_DTYPES = {
    "bool": "bool",
    "uint8": "uint8",
    "int8": "int8",
    "int16": "int16",
    "int32": "int32",
    "int64": "int64",
    "float16": "float16",
    "float32": "float32",
    "float64": "float64",
}
_COLUMN_TYPES = {
    "int": "int",
    "float": "float",
    "str": "str",
    "bool": "bool",
    "datetime.datetime": "datetime",
    "pandas.Timestamp": "datetime",
    "datetime.date": "date",
    "numpy.int64": "int",
    "numpy.float64": "float",
    "numpy.bool_": "bool",
}
_BOUNDS = {"ge": "minimum", "gt": "exclusiveMinimum", "le": "maximum", "lt": "exclusiveMaximum"}


@dataclass
class FieldInfo:
    """One field of a pydantic class (or one parameter of a function)."""

    name: str
    annotation: Any
    required: bool = True
    default: Any = None
    description: str | None = None
    constraints: dict[str, Any] = field(default_factory=dict)
    where: str = ""


def _normal(path: str) -> str:
    for old, new in _TYPING.items():
        if path.startswith(old):
            return new + path[len(old) :]
    return path


class TypeMapper:
    """Maps the annotations of one code directory. ``defs`` collects the records it meets."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.defs: dict[str, dict[str, Any]] = {}
        self._classes: dict[str, str] = {}  # record name -> canonical path of its class
        self._chains: dict[str, list[Any]] = {}

    # --- locations and names ---------------------------------------------------------------

    def where(self, obj: Any) -> str:
        """``file:line`` of a griffe object, relative to the code directory."""
        try:
            path = Path(obj.filepath)
            shown = path.relative_to(self.root).as_posix() if path.is_relative_to(self.root) else str(path)
        except (AttributeError, ValueError, TypeError):
            return "the code"
        return f"{shown}:{obj.lineno}" if getattr(obj, "lineno", None) else shown

    @staticmethod
    def canon(expr: Any) -> str | None:
        if isinstance(expr, (griffe.ExprName, griffe.ExprAttribute)):
            return _normal(expr.canonical_path)
        return None

    @staticmethod
    def target(expr: Any) -> Any:
        """The griffe object a name in the code directory refers to, or None (a library's name)."""
        if not isinstance(expr, (griffe.ExprName, griffe.ExprAttribute)):
            return None
        try:
            obj = expr.resolved
        except Exception:  # noqa: BLE001 - griffe raises several things for names it can't resolve
            return None
        return TypeMapper.final(obj)

    @staticmethod
    def final(obj: Any) -> Any:
        if isinstance(obj, griffe.Alias):
            try:
                return obj.final_target
            except Exception:  # noqa: BLE001
                return None
        return obj

    @staticmethod
    def literal(expr: Any, what: str) -> Any:
        """The value of a literal in the code, or Unreadable."""
        if isinstance(expr, (griffe.ExprName, griffe.ExprAttribute)):
            target = TypeMapper.target(expr)
            if isinstance(target, griffe.Attribute) and target.value is not None:
                return TypeMapper.literal(target.value, what)
            raise Unreadable(f"{what} `{expr}` can't be read without running the code")
        try:
            return ast.literal_eval(str(expr))
        except (ValueError, SyntaxError):
            raise Unreadable(f"{what} `{expr}` can't be read without running the code") from None

    # --- classes ---------------------------------------------------------------------------

    def chain(self, cls: Any) -> list[Any]:
        """``cls`` and its bases that live in the code directory, base classes first. Raises
        Unreadable when a base can't be resolved and isn't a library class we know."""
        key = cls.path
        if key in self._chains:
            return self._chains[key]
        found: list[Any] = []
        for base in cls.bases:
            path = self.canon(base)
            if path in _BASEMODEL or path in _PANDERA_MODELS:
                continue
            target = self.target(base)
            if isinstance(target, griffe.Class):
                found.extend(c for c in self.chain(target) if c not in found)
            else:
                raise Unreadable(
                    f"the base class `{base}` of `{cls.name}` can't be read without running the code"
                )
        found.append(cls)
        self._chains[key] = found
        return found

    def has_base(self, cls: Any, paths: set[str]) -> bool:
        for base in cls.bases:
            path = self.canon(base)
            if path in paths:
                return True
            target = self.target(base)
            if isinstance(target, griffe.Class) and self.has_base(target, paths):
                return True
        return False

    def is_pydantic(self, cls: Any) -> bool:
        return self.has_base(cls, _BASEMODEL)

    def check_no_validators(self, cls: Any) -> None:
        for member in cls.members.values():
            if isinstance(member, griffe.Function):
                for decorator in member.decorators:
                    name = (self.canon(decorator.value) or str(decorator.value)).split("(")[0].split(".")[-1]
                    if name in _VALIDATORS:
                        raise Unrepresentable(
                            f"{self.where(member)}: `@{name}` on `{cls.name}.{member.name}` can't be "
                            "expressed in a spec (a custom validator or serialiser)"
                        )

    def class_fields(self, cls: Any) -> list[FieldInfo]:
        """The fields of a pydantic class, inherited ones first, in declaration order."""
        fields: dict[str, FieldInfo] = {}
        for owner in self.chain(cls):
            self.check_no_validators(owner)
            for name, member in owner.members.items():
                if not isinstance(member, griffe.Attribute) or member.annotation is None:
                    continue
                if name.startswith("_") or name == "model_config":
                    continue
                if (
                    self.canon(getattr(member.annotation, "left", member.annotation)) or ""
                ) == "typing.ClassVar":
                    continue
                fields[name] = self.field_info(name, member)
        return list(fields.values())

    def field_info(self, name: str, member: Any) -> FieldInfo:
        info = FieldInfo(name, member.annotation, where=self.where(member))
        value = member.value
        if value is None:
            return info
        if isinstance(value, griffe.ExprCall) and self.canon(value.function) in _FIELD:
            positional = [a for a in value.arguments if not isinstance(a, griffe.ExprKeyword)]
            if positional and str(positional[0]) != "Ellipsis":
                self._set_default(info, positional[0])
            for argument in value.arguments:
                if isinstance(argument, griffe.ExprKeyword):
                    self._field_keyword(info, argument)
            return info
        if str(value) == "Ellipsis":
            return info
        self._set_default(info, value)
        return info

    def _set_default(self, info: FieldInfo, expr: Any) -> None:
        info.required = False
        info.default = self.literal(expr, f"the default of `{info.name}`")

    def _field_keyword(self, info: FieldInfo, keyword: Any) -> None:
        name = keyword.name
        if name == "default":
            self._set_default(info, keyword.value)
        elif name == "description":
            info.description = str(self.literal(keyword.value, "the description"))
        elif name in ("title", "examples", "json_schema_extra"):
            return  # not part of a python-kind schema
        elif name in (*_BOUNDS, "min_length", "max_length", "pattern"):
            info.constraints[name] = self.literal(keyword.value, f"the `{name}` bound of `{info.name}`")
        else:
            raise Unrepresentable(
                f"{info.where}: `Field({name}=…)` on `{info.name}` can't be expressed in a spec"
            )

    # --- python-kind schemas ---------------------------------------------------------------

    def schema(self, expr: Any) -> dict[str, Any]:
        """The python-kind schema of an annotation (no ``default``, no field-level ``description``)."""
        if isinstance(expr, str):
            if expr == "None":
                return {"type": "null"}
            raise Unreadable(f"the annotation `{expr}` can't be read without running the code")
        if isinstance(expr, griffe.ExprBinOp) and expr.operator == "|":
            return {"anyOf": self._members(expr)}
        if isinstance(expr, griffe.ExprSubscript):
            return self._subscript(expr)
        path = self.canon(expr)
        if path is None:
            raise Unreadable(f"the annotation `{expr}` can't be read without running the code")
        if path in _SCALARS:
            return dict(_SCALARS[path])
        if path in ("list", "dict", "tuple", "typing.List", "typing.Dict", "typing.Tuple"):
            raise Unrepresentable(
                f"`{expr}` needs its item types (for example `{path.split('.')[-1].lower()}[str]`)"
            )
        if path in ("typing.Any", "object"):
            raise Unrepresentable(f"`{expr}` says nothing about the type; use a concrete one")
        target = self.target(expr)
        if isinstance(target, griffe.Class):
            return {"$ref": f"#/$defs/{self.record(target)}"}
        if isinstance(target, griffe.Attribute) and target.value is not None:  # a module-level alias
            return self.schema(target.value)
        if isinstance(target, griffe.TypeAlias):
            return self.schema(target.value)
        if target is None and "." not in str(path) and not hasattr(builtins, str(path)):
            raise Unreadable(f"the name `{expr}` doesn't resolve to a class in the code")
        raise Unrepresentable(f"the type `{expr}` isn't one a spec can express")

    def _members(self, expr: Any) -> list[dict[str, Any]]:
        parts: list[Any] = []

        def flatten(node: Any) -> None:
            if isinstance(node, griffe.ExprBinOp) and node.operator == "|":
                flatten(node.left)
                flatten(node.right)
            else:
                parts.append(node)

        flatten(expr)
        return [self.schema(part) for part in parts]

    def _subscript(self, expr: Any) -> dict[str, Any]:
        head = self.canon(expr.left)
        inner = expr.slice
        args = list(inner.elements) if isinstance(inner, griffe.ExprTuple) else [inner]
        if head in ("list", "typing.List", "typing.Sequence", "collections.abc.Sequence"):
            return {"type": "array", "items": self.schema(args[0])}
        if head in ("dict", "typing.Dict"):
            if len(args) != 2 or self.canon(args[0]) != "str":
                raise Unrepresentable(f"`{expr}`: a mapping needs str keys (`dict[str, T]`)")
            return {"type": "object", "additionalProperties": self.schema(args[1])}
        if head in ("tuple", "typing.Tuple"):
            if len(args) == 2 and str(args[1]) == "Ellipsis":
                return {"type": "array", "items": self.schema(args[0])}
            return {
                "type": "array",
                "prefixItems": [self.schema(a) for a in args],
                "minItems": len(args),
                "maxItems": len(args),
            }
        if head == "typing.Optional":
            return {"anyOf": [self.schema(args[0]), {"type": "null"}]}
        if head == "typing.Union":
            return {"anyOf": [self.schema(a) for a in args]}
        if head == "typing.Literal":
            return self._literal(args)
        if head == "typing.Annotated":
            return self._annotated(args)
        raise Unrepresentable(f"the type `{expr}` isn't one a spec can express")

    def _literal(self, args: list[Any]) -> dict[str, Any]:
        values = [self.literal(a, "a Literal value") for a in args]
        kinds = {type(v) for v in values}
        names = {str: "string", bool: "boolean", int: "integer"}
        if len(kinds) != 1 or next(iter(kinds)) not in names:
            raise Unrepresentable("a Literal of mixed or unsupported value types isn't expressible")
        kind = names[next(iter(kinds))]
        if len(values) == 1:
            return {"const": values[0], "type": kind}
        return {"enum": values, "type": kind}

    def _annotated(self, args: list[Any]) -> dict[str, Any]:
        schema = self.schema(args[0])
        for meta in args[1:]:
            if isinstance(meta, griffe.ExprCall) and self.canon(meta.function) in _FIELD:
                info = FieldInfo("(annotated)", None, where="the annotation")
                for argument in meta.arguments:
                    if isinstance(argument, griffe.ExprKeyword):
                        self._field_keyword(info, argument)
                    else:
                        self._set_default(info, argument)
                schema = self.constrain(schema, info)
                if not info.required:
                    schema = {**schema, "default": info.default}
            else:
                raise Unrepresentable(f"the annotation metadata `{meta}` can't be expressed in a spec")
        return schema

    def constrain(self, schema: dict[str, Any], info: FieldInfo) -> dict[str, Any]:
        """``schema`` with the field's bounds and description (members of an ``anyOf`` that are not
        null get the bounds)."""
        result = dict(schema)
        targets = [m for m in result["anyOf"] if m.get("type") != "null"] if "anyOf" in result else [result]
        for key, value in info.constraints.items():
            for member in targets:
                kind = member.get("type")
                if key in _BOUNDS and kind in ("integer", "number"):
                    member[_BOUNDS[key]] = value
                elif key in ("min_length", "max_length") and kind in ("string", "array"):
                    stem = "Length" if kind == "string" else "Items"
                    member[f"{key.split('_')[0]}{stem}"] = value
                elif key == "pattern" and kind == "string":
                    member["pattern"] = value
                else:
                    raise Unrepresentable(
                        f"{info.where}: `{key}` on `{info.name}` doesn't apply to its type "
                        f"({kind or 'a record'})"
                    )
        if info.description:
            result["description"] = info.description
        return result

    def field_schema(self, info: FieldInfo) -> dict[str, Any]:
        """A record property or a parameter: the annotation's schema with the field's bounds,
        description and default."""
        schema = self.constrain(self.schema(info.annotation), info)
        if not info.required:
            schema["default"] = info.default
        return schema

    def record(self, cls: Any) -> str:
        """Register a pydantic class as a record in ``$defs``; returns its name."""
        name = cls.name
        if name in self._classes:
            if self._classes[name] != cls.path:
                raise Unrepresentable(
                    f"{self.where(cls)}: two records are named `{name}` "
                    f"({self._classes[name]} and {cls.path})"
                )
            return name
        if not self.is_pydantic(cls):
            raise Unrepresentable(
                f"{self.where(cls)}: `{cls.name}` is a class that isn't a pydantic model, "
                "so a spec can't express it"
            )
        self._classes[name] = cls.path
        self.defs[name] = {}  # in place first: a record may refer to itself
        properties: dict[str, Any] = {}
        required: list[str] = []
        try:
            for info in self.class_fields(cls):
                properties[info.name] = self.field_schema(info)
                if info.required:
                    required.append(info.name)
        except (Unreadable, Unrepresentable):
            del self.defs[name], self._classes[name]
            raise
        body: dict[str, Any] = {"type": "object", "properties": properties}
        if required:
            body["required"] = required
        body["additionalProperties"] = False
        if cls.docstring is not None:
            body["description"] = inspect.cleandoc(cls.docstring.value)
        self.defs[name] = body
        return name

    # --- IO fields -------------------------------------------------------------------------

    def io_field(self, info: FieldInfo) -> tuple[dict[str, Any], dict[tuple[str, ...], str]]:
        """A tensor, a table or a python-kind field from one annotation, and the gaps inside it
        (paths relative to the field, each with its reason)."""
        expr = info.annotation
        head = self.canon(expr.left) if isinstance(expr, griffe.ExprSubscript) else None
        if head in _NDARRAY:
            field_, gaps = self._tensor(expr, info)
        elif head in _DATAFRAME:
            field_, gaps = self._table(expr, info), {}
        else:
            field_, gaps = {"kind": "python", "schema": self.constrain(self.schema(expr), info)}, {}
            description = field_["schema"].pop("description", None)
            if not info.required:
                raise Unrepresentable(
                    f"{info.where}: `{info.name}` has a default; inputs and outputs have none "
                    "(put an optional value in `parameters`)"
                )
            if description:
                field_["description"] = description
            return field_, gaps
        if info.description:
            field_["description"] = info.description
        return field_, gaps

    def _tensor(self, expr: Any, info: FieldInfo) -> tuple[dict[str, Any], dict[tuple[str, ...], str]]:
        args = list(expr.slice.elements) if isinstance(expr.slice, griffe.ExprTuple) else [expr.slice]
        if len(args) != 2:
            raise Unreadable(f'`{expr}` needs a shape and a dtype: `NDArray[Shape["4"], Float32]`')
        shape_expr, dtype_expr = args
        out: dict[str, Any] = {"kind": "tensor"}
        gaps: dict[tuple[str, ...], str] = {}
        dtype_path = self.canon(dtype_expr) or ""
        dtype = _DTYPES.get(dtype_path.rsplit(".", 1)[-1].lower().replace("uint", "uint"))
        if dtype is None:
            gaps[("dtype",)] = f"the dtype `{dtype_expr}` isn't one of {', '.join(_DTYPES)}"
        else:
            out["dtype"] = dtype
        if not (isinstance(shape_expr, griffe.ExprSubscript) and self.canon(shape_expr.left) in _SHAPE):
            gaps[("shape",)] = f'the shape `{shape_expr}` isn\'t `Shape["…"]`'
            return out, gaps
        text = self._shape_text(shape_expr.slice)
        dims: list[int] = []
        for part in str(text).split(","):
            token = part.strip().split(" ")[0] if part.strip() else ""
            if re.fullmatch(r"\d+", token) and int(token) >= 1:
                dims.append(int(token))
            else:
                gaps[("shape",)] = (
                    f"the shape `{text}` has a dimension that isn't a fixed size (`{part.strip()}`): "
                    "state its name, min and max"
                )
                return out, gaps
        out["shape"] = dims
        return out, gaps

    def _shape_text(self, slice_: Any) -> str:
        """The shape as numpydantic's string form (``"3, 4"``): either the string itself, or the
        ``Shape[L[3], L[4], int]`` form, where ``L[n]`` is a fixed size and ``int`` any size (``*``)."""
        elements = list(slice_.elements) if isinstance(slice_, griffe.ExprTuple) else [slice_]
        if isinstance(slice_, griffe.ExprTuple) and elements and all(isinstance(e, str) for e in elements):
            return ", ".join(elements)  # griffe splits the string `"3, 4"` at its commas
        if len(elements) == 1 and not (
            isinstance(elements[0], griffe.ExprSubscript) or self.canon(elements[0]) in _INT
        ):
            return str(self.literal(elements[0], "the shape"))
        parts: list[str] = []
        for element in elements:
            if isinstance(element, griffe.ExprSubscript) and self.canon(element.left) in _LITERAL:
                parts.append(str(self.literal(element.slice, "the dimension")))
            elif self.canon(element) in _INT:
                parts.append("*")
            else:
                raise Unreadable(f"the dimension `{element}` isn't `Literal[n]` or `int`")
        return ", ".join(parts)

    def _table(self, expr: Any, info: FieldInfo) -> dict[str, Any]:
        model = self.target(expr.slice)
        if not isinstance(model, griffe.Class) or not self.has_base(model, _PANDERA_MODELS):
            raise Unreadable(f"`{expr.slice}` doesn't resolve to a pandera DataFrameModel in the code")
        columns: dict[str, Any] = {}
        for owner in self.chain(model):
            for name, member in owner.members.items():
                if (
                    not isinstance(member, griffe.Attribute)
                    or member.annotation is None
                    or name.startswith("_")
                ):
                    continue
                column_name, column = self._column(name, member)
                columns[column_name] = column
        if not columns:
            raise Unrepresentable(f"{self.where(model)}: `{model.name}` has no columns")
        return {"kind": "table", "columns": columns}

    def _column(self, name: str, member: Any) -> tuple[str, dict[str, Any]]:
        annotation = member.annotation
        if not (isinstance(annotation, griffe.ExprSubscript) and self.canon(annotation.left) in _SERIES):
            raise Unrepresentable(
                f"{self.where(member)}: column `{name}` must be annotated `Series[<type>]` "
                "(an optional or other annotation can't be expressed in a spec)"
            )
        element = self.canon(annotation.slice)
        kind = _COLUMN_TYPES.get(element or "")
        if kind is None:
            raise Unrepresentable(
                f"{self.where(member)}: column `{name}` has type `{annotation.slice}`, "
                "which a spec can't express"
            )
        column: dict[str, Any] = {"type": kind, "nullable": False}
        column_name = name
        value = member.value
        if isinstance(value, griffe.ExprCall) and self.canon(value.function) in _PANDERA_FIELD:
            for argument in value.arguments:
                if not isinstance(argument, griffe.ExprKeyword):
                    raise Unrepresentable(
                        f"{self.where(member)}: column `{name}`: give `Field` options by keyword"
                    )
                key = argument.name
                literal = self.literal(argument.value, f"the `{key}` of column `{name}`")
                if key == "nullable":
                    column["nullable"] = bool(literal)
                elif key in ("ge", "le") and kind in ("int", "float"):
                    column["minimum" if key == "ge" else "maximum"] = literal
                elif key == "isin" and kind == "str":
                    column["enum"] = list(literal)
                elif key == "alias":
                    column_name = str(literal)
                elif key == "description":
                    column["description"] = str(literal)
                else:
                    raise Unrepresentable(
                        f"{self.where(member)}: `Field({key}=…)` on column `{name}` "
                        "can't be expressed in a spec"
                    )
        elif value is not None:
            raise Unrepresentable(
                f"{self.where(member)}: column `{name}` has a value that isn't `pandera.Field(…)`"
            )
        return column_name, column
