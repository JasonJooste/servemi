"""The table wire adapter (R-FUNC-SPEC-015): rows in and out, errors naming the row and column."""

from __future__ import annotations

import json


def customer(**changes):
    row = {
        "age": 31,
        "city": None,
        "seen": "2026-11-26",
        "updated": "2026-11-26T10:02:11+00:00",
        "active": True,
    }
    row.update(changes)
    return row


def errors(run):
    assert run.returncode == 2, run.stderr.decode()
    return {e["path"]: e["message"] for e in json.loads(run.stdout)["error"]["errors"]}


def test_one_row_in_one_row_out(table):
    run = table.cli("predict", stdin=json.dumps({"inputs": {"customers": customer(city="Oslo")}}))
    assert run.returncode == 0, run.stderr.decode()
    assert json.loads(run.stdout) == {"outputs": {"result": {"age": 31, "city": "Oslo", "double": 62.0}}}


def test_a_batch_is_a_list_of_rows(table, table_batched):
    body = json.dumps({"inputs": {"customers": [customer(age=1), customer(age=2, city="Lima")]}})
    for built in (table, table_batched):
        run = built.cli("predict", "--batch", stdin=body)
        assert run.returncode == 0, run.stderr.decode()
        assert json.loads(run.stdout)["outputs"]["result"] == [
            {"age": 1, "city": None, "double": 2.0},
            {"age": 2, "city": "Lima", "double": 4.0},
        ]


def test_a_single_item_of_a_batched_model(table_batched):
    run = table_batched.cli("predict", stdin=json.dumps({"inputs": {"customers": customer()}}))
    assert run.returncode == 0, run.stderr.decode()
    assert json.loads(run.stdout)["outputs"]["result"] == {"age": 31, "city": None, "double": 62.0}


def test_a_row_with_a_missing_or_extra_column_names_it(table):
    row = customer()
    del row["seen"]
    assert errors(table.cli("predict", stdin=json.dumps({"inputs": {"customers": row}}))) == {
        "inputs.customers.seen": "column is missing"
    }
    found = errors(table.cli("predict", stdin=json.dumps({"inputs": {"customers": customer(extra=1)}})))
    assert found == {"inputs.customers.extra": "unknown column 'extra'"}


def test_cells_are_checked_with_the_row_and_column(table):
    body = json.dumps({"inputs": {"customers": [customer(), customer(age=200)]}})
    assert errors(table.cli("predict", "--batch", stdin=body)) == {
        "inputs.customers.rows[1].age": "expected at most 150, got 200"
    }
    cases = {
        "age": ("x", "expected an integer"),
        "city": ("Paris", "expected one of ['Oslo', 'Lima'], got 'Paris'"),
        "active": (1, "expected true or false"),
        "updated": ("2026-11-26T10:02:11", "expected an ISO 8601 date and time with an offset"),
        "seen": ("26/11/2026", "expected an ISO 8601 date"),
    }
    for column, (value, message) in cases.items():
        found = errors(
            table.cli("predict", stdin=json.dumps({"inputs": {"customers": customer(**{column: value})}}))
        )
        assert found == {f"inputs.customers.{column}": message}, column


def test_null_is_refused_in_a_column_that_is_not_nullable(table):
    found = errors(table.cli("predict", stdin=json.dumps({"inputs": {"customers": customer(age=None)}})))
    assert found == {"inputs.customers.age": "must not be null"}


def test_the_example_passes(table):
    assert table.cli("test").stdout.decode().splitlines() == ["PASS one-row"]


def test_the_python_api_takes_data_frames(table):
    import pandas as pd

    module = table.load()
    model = module.Model()
    frame = pd.DataFrame([customer(age=5)])
    frame["seen"] = pd.to_datetime(frame["seen"]).dt.date
    frame["updated"] = pd.to_datetime(frame["updated"], utc=True)
    outputs = model.predict(module.Inputs(customers=frame))
    assert outputs.result["double"].tolist() == [10.0]


def test_a_single_item_is_one_row_and_wire_rows_are_refused_in_python(table):
    import pandas as pd
    import pytest
    from pydantic import ValidationError

    module = table.load()
    frame = pd.DataFrame([customer(age=5)] * 2)
    frame["seen"] = pd.to_datetime(frame["seen"]).dt.date
    frame["updated"] = pd.to_datetime(frame["updated"], utc=True)
    with pytest.raises(ValidationError, match="expected one row, got 2"):
        module.Inputs(customers=frame)
    with pytest.raises(ValidationError, match="expected a pandas DataFrame"):
        module.Inputs(customers=customer())  # the row object is the wire form, not a Python value


def test_casting_of_table_columns():
    import pandas as pd
    import pytest
    from pydantic_core import PydanticCustomError

    from servemi_inference_runtime import Table

    columns = {"x": {"type": "float", "nullable": False}}
    ints = pd.DataFrame({"x": [1, 2]})
    assert Table(columns, batch=True).validate(ints)["x"].dtype == "float64"  # safe: int to float
    with pytest.raises(PydanticCustomError, match="io.casting is exact"):
        Table(columns, batch=True, casting="exact").validate(ints)
    floats = pd.DataFrame({"x": [1.0, 2.0]})
    assert Table(columns, batch=True, casting="exact").validate(floats)["x"].tolist() == [1.0, 2.0]
    with pytest.raises(PydanticCustomError, match="expected a number"):
        Table(columns, batch=True).validate(pd.DataFrame({"x": [True, False]}))  # a bool is never a number
