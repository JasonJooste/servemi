"""The table field type of the generated IO classes (MVP-D-015, MVP-D-057).

``Table`` is the metadata of a generated field, ``Annotated[pd.DataFrame, Table(...)]``. In Python it
checks an in-memory data frame: its columns' dtypes under the spec's casting rule (``io.casting``),
then each cell, naming the row and the column, then the Pandera schema built from the same columns,
so what the model receives is what the spec says. A single item is a data frame of one row. Its
JSON form, row objects, belongs to the JSON codec (:mod:`.codec_json`).
"""

import datetime as dt
from collections.abc import Mapping
from typing import Any, Literal

import pandas as pd
import pandera.pandas as pa
from pydantic import GetCoreSchemaHandler, GetJsonSchemaHandler
from pydantic_core import PydanticCustomError, core_schema

from . import codec_json

__all__ = ["Table"]

Casting = Literal["safe", "exact"]


def _fail(message: str, subpath: str | None = None) -> PydanticCustomError:
    return PydanticCustomError("table", message, {"subpath": subpath} if subpath else None)


def _dtypes(kind: str, nullable: bool) -> tuple[str, ...]:
    """The pandas dtypes a column of ``kind`` has in memory (``exact`` accepts only these)."""
    return {
        "int": ("Int64",) if nullable else ("int64",),
        "bool": ("boolean",) if nullable else ("bool",),
        "float": ("float64",),
        "str": ("object", "string"),
        "date": ("object",),
    }.get(kind, ())


class Table:
    def __init__(
        self,
        columns: Mapping[str, Mapping[str, Any]],
        *,
        batch: bool = False,
        casting: Casting = "safe",
        description: str | None = None,
    ) -> None:
        self.columns = {name: dict(spec) for name, spec in columns.items()}
        self.batch = batch
        self.casting = casting
        self.description = description
        self.schema = self._pandera_schema()

    # -- pydantic ----------------------------------------------------------------------------

    def __get_pydantic_core_schema__(self, source: Any, handler: GetCoreSchemaHandler) -> Any:
        return core_schema.json_or_python_schema(
            json_schema=core_schema.no_info_plain_validator_function(self.from_json),
            python_schema=core_schema.no_info_plain_validator_function(self.validate),
            serialization=core_schema.plain_serializer_function_ser_schema(self.to_json, when_used="json"),
        )

    def __get_pydantic_json_schema__(self, schema: Any, handler: GetJsonSchemaHandler) -> dict[str, Any]:
        return codec_json.table_json_schema(self.columns, batch=self.batch, description=self.description)

    # -- validating --------------------------------------------------------------------------

    def validate(self, value: Any) -> pd.DataFrame:
        """An in-memory data frame: one row for a single item, at least one for a batch."""
        if not isinstance(value, pd.DataFrame):
            raise _fail(f"expected a pandas DataFrame, got {type(value).__name__}")
        if set(map(str, value.columns)) != set(self.columns):
            raise _fail(f"expected columns {list(self.columns)}, got {[str(c) for c in value.columns]}")
        if self.batch and len(value) == 0:
            raise _fail("a batch needs at least 1 row, got 0")
        if not self.batch and len(value) != 1:
            raise _fail(f"expected one row, got {len(value)}")
        if self.casting == "exact":
            for name, spec in self.columns.items():
                dtype = str(value[name].dtype)
                allowed = _dtypes(spec["type"], bool(spec.get("nullable")))
                if spec["type"] == "datetime":
                    ok = dtype.startswith("datetime64[") and dtype.endswith(", UTC]")
                else:
                    ok = dtype in allowed
                if not ok:
                    raise _fail(f"column '{name}' has dtype {dtype} (io.casting is exact)", name)
        prefix = "rows" if self.batch else ""
        rows = [
            (f"{prefix}[{number}]" if prefix else "", self._plain_row(row))
            for number, row in enumerate(value.to_dict("records"))
        ]
        return self._frame(rows)

    def from_json(self, value: Any) -> pd.DataFrame:
        return self._frame(codec_json.table_rows_from_json(value, self.columns, batch=self.batch))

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

    def _frame(self, rows: list[tuple[str, dict[str, Any]]]) -> pd.DataFrame:
        cells: dict[str, list[Any]] = {name: [] for name in self.columns}
        for at, row in rows:
            for name in row:
                if name not in self.columns:
                    raise _fail(f"unknown column '{name}'", f"{at}.{name}" if at else str(name))
            for name, spec in self.columns.items():
                where = f"{at}.{name}" if at else name
                if name not in row:
                    raise _fail("column is missing", where)
                cells[name].append(self._cell(row[name], spec, where))
        frame = pd.DataFrame(
            {name: self._series(values, self.columns[name]) for name, values in cells.items()}
        )
        try:
            return self.schema.validate(frame)
        except pa.errors.SchemaError as error:
            raise _fail(f"the table is not valid: {error}") from None

    def _cell(self, value: Any, spec: Mapping[str, Any], where: str) -> Any:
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
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise _fail("expected a number", where)
            value = float(value)
        elif kind == "str":
            if not isinstance(value, str):
                raise _fail("expected text", where)
        elif kind == "datetime":
            if not isinstance(value, dt.datetime) or value.tzinfo is None:
                raise _fail("expected an ISO 8601 date and time with an offset", where)
        elif kind == "date":
            if isinstance(value, dt.datetime) or not isinstance(value, dt.date):
                raise _fail("expected an ISO 8601 date", where)
        if kind in ("int", "float"):
            if spec.get("minimum") is not None and value < spec["minimum"]:
                raise _fail(f"expected at least {spec['minimum']}, got {value}", where)
            if spec.get("maximum") is not None and value > spec["maximum"]:
                raise _fail(f"expected at most {spec['maximum']}, got {value}", where)
        if spec.get("enum") and value not in spec["enum"]:
            raise _fail(f"expected one of {spec['enum']}, got {value!r}", where)
        return value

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

    def rows(self, frame: pd.DataFrame) -> list[dict[str, Any]]:
        """The rows of a checked data frame as Python values, in the columns' order."""
        out = []
        for row in frame.to_dict("records"):
            out.append({name: self._out(row.get(name), self.columns[name]) for name in self.columns})
        return out

    def to_json(self, value: Any) -> Any:
        frame = value if isinstance(value, pd.DataFrame) else self.validate(value)
        return codec_json.table_to_json(self.rows(frame), batch=self.batch)

    @staticmethod
    def _out(value: Any, spec: Mapping[str, Any]) -> Any:
        if (
            value is None
            or value is pd.NA
            or value is pd.NaT
            or (isinstance(value, float) and value != value)
        ):
            if spec["type"] == "float" and not spec.get("nullable") and isinstance(value, float):
                return value  # a real NaN stays a number; the codec writes it as "NaN"
            return None
        if isinstance(value, pd.Timestamp):
            return value.to_pydatetime()
        if hasattr(value, "item") and not isinstance(value, (str, bytes)):
            return value.item()
        return value
