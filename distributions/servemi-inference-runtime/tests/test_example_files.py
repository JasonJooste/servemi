"""Example files (R-FUNC-SPEC-012): a table file holds an example's one item, one row (MVP-D-069)."""

from __future__ import annotations

import pytest

from servemi_inference_runtime.testing import resolve_example


def write(tmp_path, text):
    base = tmp_path / "_examples"
    base.mkdir(exist_ok=True)
    (base / "rows.csv").write_text(text, encoding="utf-8")


def example():
    return {"request": {"inputs": {"data": {"file": "rows.csv"}}, "parameters": {}}}


def test_a_table_file_is_its_one_row(tmp_path):
    write(tmp_path, "area,rooms\n100.0,3\n")
    found = example()
    resolve_example(found, tmp_path)
    assert found["request"]["inputs"]["data"] == {"area": 100.0, "rooms": 3}


def test_a_table_file_with_more_rows_says_so(tmp_path):
    write(tmp_path, "area,rooms\n100.0,3\n50.0,2\n")
    with pytest.raises(ValueError, match="holds 2 rows; an example is one item"):
        resolve_example(example(), tmp_path)
