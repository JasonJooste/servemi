# SPDX-License-Identifier: MIT-0
"""The table field's wire adapter (MVP-D-015): row objects <-> ``pandas.DataFrame``.

A single item is one row object and a batch is a list of row objects (MVP-V-012). Each cell is
checked on its way in, with the row and column named; the data frame is then checked against the
Pandera schema built from the same columns, so what the model receives is what the spec says.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Mapping, Sequence
from typing import Any

import pandas as pd
import pandera.pandas as pa
from pydantic import GetCoreSchemaHandler, GetJsonSchemaHandler
from pydantic_core import PydanticCustomError, core_schema

from ._wire import NON_FINITE

__all__ = ["WireTable"]

_JSON_TYPES = {
    "bool": {"type": "boolean"},
    "int": {"type": "integer"},
    "float": {"anyOf": [{"type": "number"}, {"enum": list(NON_FINITE)}]},
    "str": {"type": "string"},
    "datetime": {"type": "string", "format": "date-time"},
    "date": {"type": "string", "format": "date"},
}


def _fail(message: str, subpath: str | None = None) -> PydanticCustomError:
    return PydanticCustomError("wire_table", message, {"subpath": subpath} if subpath else None)


class WireTable:
    def __init__(
        self,
        columns: Mapping[str, Mapping[str, Any]],
        *,
        batch: bool = False,
        description: str | None = None,
    ) -> None:
        self.columns = {name: dict(spec) for name, spec in columns.items()}
        self.batch = batch
        self.description = description
        self.schema = self._pandera_schema()

    # -- pydantic ----------------------------------------------------------------------------

    def __get_pydantic_core_schema__(self, source: Any, handler: GetCoreSchemaHandler) -> Any:
        return core_schema.no_info_plain_validator_function(
            self.validate,
            serialization=core_schema.plain_serializer_function_ser_schema(self.to_wire, when_used="always"),
        )

    def __get_pydantic_json_schema__(self, schema: Any, handler: GetJsonSchemaHandler) -> dict[str, Any]:
        return self.json_schema()

    def json_schema(self) -> dict[str, Any]:
        properties: dict[str, Any] = {}
        for name, spec in self.columns.items():
            item = dict(_JSON_TYPES[spec["type"]])
            if spec.get("enum"):
                item["enum"] = list(spec["enum"])
            for key, word in (("minimum", "minimum"), ("maximum", "maximum")):
                if spec.get(key) is not None:
                    item[word] = spec[key]
            if spec.get("nullable"):
                item = {"anyOf": [item, {"type": "null"}]}
            if spec.get("description"):
                item["description"] = spec["description"]
            properties[name] = item
        row = {
            "type": "object",
            "properties": properties,
            "required": list(self.columns),
            "additionalProperties": False,
        }
        schema: dict[str, Any] = {"type": "array", "items": row, "minItems": 1} if self.batch else row
        if self.description:
            schema["description"] = self.description
        return schema

    # -- validating --------------------------------------------------------------------------

    def validate(self, value: Any) -> pd.DataFrame:
        if isinstance(value, pd.DataFrame):
            rows = [self._plain_row(row) for row in value.to_dict("records")]
            if list(value.columns) != list(self.columns) and set(value.columns) != set(self.columns):
                raise _fail(f"expected columns {list(self.columns)}, got {[str(c) for c in value.columns]}")
            return self._frame(rows, from_memory=True)
        if self.batch:
            if not isinstance(value, Sequence) or isinstance(value, (str, bytes)):
                raise _fail("expected a list of row objects")
            rows = list(value)
            if not rows:
                raise _fail("a batch needs at least 1 row, got 0")
        else:
            if not isinstance(value, Mapping):
                raise _fail("expected one row object")
            rows = [value]
        return self._frame(rows, from_memory=False)

    @staticmethod
    def _plain_row(row: Mapping[Any, Any]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for key, cell in row.items():
            if cell is pd.NA or (isinstance(cell, float) and cell != cell) or cell is pd.NaT:
                cell = None
            elif isinstance(cell, pd.Timestamp):
                cell = cell.to_pydatetime()
            elif hasattr(cell, "item") and not isinstance(cell, (str, bytes)):
                cell = cell.item()
            out[str(key)] = cell
        return out

    def _frame(self, rows: list[Any], *, from_memory: bool) -> pd.DataFrame:
        prefix = "rows" if self.batch else None
        cells: dict[str, list[Any]] = {name: [] for name in self.columns}
        for number, row in enumerate(rows):
            at = f"{prefix}[{number}]" if prefix else ""
            if not isinstance(row, Mapping):
                raise _fail("expected a row object", at or None)
            for name in row:
                if name not in self.columns:
                    raise _fail(f"unknown column '{name}'", f"{at}.{name}" if at else str(name))
            for name, spec in self.columns.items():
                where = f"{at}.{name}" if at else name
                if name not in row:
                    raise _fail("column is missing", where)
                cells[name].append(self._cell(row[name], spec, where, from_memory))
        frame = pd.DataFrame(
            {name: self._series(values, self.columns[name]) for name, values in cells.items()}
        )
        try:
            return self.schema.validate(frame)
        except pa.errors.SchemaError as error:
            raise _fail(f"the table is not valid: {error}") from None

    def _cell(self, value: Any, spec: Mapping[str, Any], where: str, from_memory: bool) -> Any:
        if value is None:
            if not spec.get("nullable"):
                raise _fail("must not be null", where)
            return None
        kind = spec["type"]
        if kind == "bool":
            if not isinstance(value, bool):
                raise _fail("expected true or false", where)
        elif kind == "int":
            if isinstance(value, bool) or not isinstance(value, int):
                raise _fail("expected an integer", where)
        elif kind == "float":
            if isinstance(value, str):
                if value not in NON_FINITE:
                    raise _fail('expected a number, "NaN", "Infinity" or "-Infinity"', where)
                return NON_FINITE[value]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise _fail("expected a number", where)
            value = float(value)
        elif kind == "str":
            if not isinstance(value, str):
                raise _fail("expected text", where)
        elif kind == "datetime":
            value = self._datetime(value, where)
        elif kind == "date":
            value = self._date(value, where)
        if kind in ("int", "float"):
            if spec.get("minimum") is not None and value < spec["minimum"]:
                raise _fail(f"expected at least {spec['minimum']}, got {value}", where)
            if spec.get("maximum") is not None and value > spec["maximum"]:
                raise _fail(f"expected at most {spec['maximum']}, got {value}", where)
        if spec.get("enum") and value not in spec["enum"]:
            raise _fail(f"expected one of {spec['enum']}, got {value!r}", where)
        return value

    @staticmethod
    def _datetime(value: Any, where: str) -> dt.datetime:
        if isinstance(value, dt.datetime):
            parsed = value
        elif isinstance(value, str):
            try:
                parsed = dt.datetime.fromisoformat(value)
            except ValueError:
                raise _fail("expected an ISO 8601 date and time with an offset", where) from None
        else:
            raise _fail("expected an ISO 8601 date and time with an offset", where)
        if parsed.tzinfo is None:
            raise _fail("expected an ISO 8601 date and time with an offset", where)
        return parsed

    @staticmethod
    def _date(value: Any, where: str) -> dt.date:
        if isinstance(value, dt.datetime):
            raise _fail("expected an ISO 8601 date", where)
        if isinstance(value, dt.date):
            return value
        if isinstance(value, str):
            try:
                return dt.date.fromisoformat(value)
            except ValueError:
                pass
        raise _fail("expected an ISO 8601 date", where)

    @staticmethod
    def _series(values: list[Any], spec: Mapping[str, Any]) -> pd.Series:
        kind, nullable = spec["type"], bool(spec.get("nullable"))
        if kind == "int":
            return pd.Series(values, dtype="Int64" if nullable else "int64")
        if kind == "bool":
            return pd.Series(values, dtype="boolean" if nullable else "bool")
        if kind == "float":
            return pd.Series([float("nan") if v is None else v for v in values], dtype="float64")
        if kind == "datetime":
            return pd.Series(pd.to_datetime(values, utc=True))
        return pd.Series(values, dtype="object")

    def _pandera_schema(self) -> Any:
        columns = {}
        for name, spec in self.columns.items():
            nullable = bool(spec.get("nullable"))
            dtype = {
                "int": "Int64" if nullable else "int64",
                "bool": "boolean" if nullable else "bool",
                "float": "float64",
            }.get(spec["type"])
            checks = []
            if spec.get("minimum") is not None:
                checks.append(pa.Check.ge(spec["minimum"]))
            if spec.get("maximum") is not None:
                checks.append(pa.Check.le(spec["maximum"]))
            if spec.get("enum"):
                checks.append(pa.Check.isin(list(spec["enum"])))
            columns[name] = pa.Column(dtype, checks=checks, nullable=nullable, coerce=False)
        return pa.DataFrameSchema(columns, strict=True)

    # -- serialising -------------------------------------------------------------------------

    def to_wire(self, value: Any) -> Any:
        frame = value if isinstance(value, pd.DataFrame) else self.validate(value)
        rows = [
            {name: self._out(row.get(name), self.columns[name]) for name in self.columns}
            for row in frame.to_dict("records")
        ]
        if self.batch:
            return rows
        if len(rows) != 1:
            raise _fail(f"expected one row, got {len(rows)}")
        return rows[0]

    @staticmethod
    def _out(value: Any, spec: Mapping[str, Any]) -> Any:
        if (
            value is None
            or value is pd.NA
            or value is pd.NaT
            or (isinstance(value, float) and value != value)
        ):
            if spec["type"] == "float" and not spec.get("nullable") and isinstance(value, float):
                return value  # a real NaN stays a number; to_jsonable writes it as "NaN"
            return None
        if (
            hasattr(value, "item")
            and not isinstance(value, (str, bytes))
            and not isinstance(value, pd.Timestamp)
        ):
            value = value.item()
        if isinstance(value, pd.Timestamp):
            return value.to_pydatetime().isoformat().replace("+00:00", "Z")
        if isinstance(value, dt.datetime):
            return value.isoformat()
        if isinstance(value, dt.date):
            return value.isoformat()
        return value
