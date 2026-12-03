"""Example files (R-FUNC-SPEC-012): a batched model's table file holds one row (MVP-D-069)."""

from __future__ import annotations

import pytest

from servemi_inference_runtime.testing import resolve_example


def write(tmp_path, name, text):
    base = tmp_path / "_examples"
    base.mkdir(exist_ok=True)
    (base / name).write_text(text, encoding="utf-8")


def example(row):
    value = {"file": "rows.csv", **({"row": True} if row else {})}
    return {"request": {"inputs": {"data": value}, "parameters": {}}}


def test_a_table_file_is_a_list_of_rows(tmp_path):
    write(tmp_path, "rows.csv", "area,rooms\n100.0,3\n50.0,2\n")
    found = example(row=False)
    resolve_example(found, tmp_path)
    assert found["request"]["inputs"]["data"] == [{"area": 100.0, "rooms": 3}, {"area": 50.0, "rooms": 2}]


def test_a_row_file_is_its_one_row(tmp_path):
    write(tmp_path, "rows.csv", "area,rooms\n100.0,3\n")
    found = example(row=True)
    resolve_example(found, tmp_path)
    assert found["request"]["inputs"]["data"] == {"area": 100.0, "rooms": 3}


def test_a_row_file_with_more_rows_says_so(tmp_path):
    write(tmp_path, "rows.csv", "area,rooms\n100.0,3\n50.0,2\n")
    with pytest.raises(ValueError, match="holds 2 rows; an example of a batched model is one item"):
        resolve_example(example(row=True), tmp_path)
