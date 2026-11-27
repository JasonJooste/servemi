"""An MLflow signature as the spec's IO (MVP-D-011, R-FUNC-IMP-020)."""

from __future__ import annotations

import json

from servemi_import_mlflow.signature import read_signature


def sig(inputs=None, outputs=None, params=None):
    dump = lambda v: None if v is None else json.dumps(v)  # noqa: E731
    return {"inputs": dump(inputs), "outputs": dump(outputs), "params": dump(params)}


def tensor(shape, dtype="float32", name=None):
    item = {"type": "tensor", "tensor-spec": {"dtype": dtype, "shape": shape}}
    return {**item, "name": name} if name else item


def test_named_tensors_a_parameter_and_a_bare_output():
    io = read_signature(
        sig(
            [tensor([-1, 3], name="left"), tensor([-1, 3], "int64", "right")],
            [tensor([-1, 3])],
            [{"name": "factor", "type": "double", "default": 1.0, "shape": None}],
        )
    )
    assert io.errors == [] and io.inputs_form == "named-tensors"
    assert io.inputs == {
        "left": {"kind": "tensor", "dtype": "float32", "shape": [3]},
        "right": {"kind": "tensor", "dtype": "int64", "shape": [3]},
    }
    assert io.outputs == {"predictions": {"kind": "tensor", "dtype": "float32", "shape": [3]}}
    assert io.output_names == {"predictions": None}
    assert io.parameters == {"factor": {"type": "number", "default": 1.0}}


def test_an_unnamed_input_is_called_data():
    io = read_signature(sig([tensor([-1, 4])], [tensor([-1], "float64")]))
    assert io.inputs_form == "unnamed-tensor" and list(io.inputs) == ["data"]
    assert io.outputs["predictions"]["shape"] == []


def test_named_columns_are_a_table_and_an_unnamed_column_a_python_list():
    io = read_signature(
        sig(
            [
                {"type": "double", "name": "area", "required": True},
                {"type": "long", "name": "sepal length (cm)", "required": False},
                {"type": "string", "name": "city"},
                {"type": "datetime", "name": "seen"},
                {"type": "boolean", "name": "ok"},
            ],
            [{"type": "double", "required": True}],
        )
    )
    assert io.errors == [] and io.inputs_form == "table"
    columns = io.inputs["data"]["columns"]
    assert columns["area"] == {"type": "float", "nullable": False}
    assert columns["sepal length (cm)"] == {"type": "int", "nullable": True}
    assert [columns[c]["type"] for c in ("city", "seen", "ok")] == ["str", "datetime", "bool"]
    assert io.outputs == {"predictions": {"kind": "python", "schema": {"type": "number"}}}


def test_named_output_columns_are_one_table():
    io = read_signature(
        sig([tensor([-1, 2])], [{"type": "double", "name": "score"}, {"type": "string", "name": "label"}])
    )
    assert io.outputs == {
        "predictions": {
            "kind": "table",
            "columns": {
                "score": {"type": "float", "nullable": False},
                "label": {"type": "str", "nullable": False},
            },
        }
    }


def test_a_name_that_is_not_a_servemi_name_is_made_one_and_mapped_back():
    io = read_signature(
        sig(
            [tensor([-1, 3], name="input-ids"), tensor([-1, 3], name="Mask 2")],
            [tensor([-1])],
            [{"name": "Top-K", "type": "long", "default": 3, "shape": None}],
        )
    )
    assert io.errors == [] and list(io.inputs) == ["input_ids", "mask_2"]
    assert io.input_names == {"input_ids": "input-ids", "mask_2": "Mask 2"}
    assert io.parameter_names == {"top_k": "Top-K"}
    assert {path for path, _ in io.defaults} == {
        ("io", "inputs", "input_ids"),
        ("io", "inputs", "mask_2"),
        ("io", "parameters", "top_k"),
    }


def test_a_free_dimension_is_a_gap_with_a_suggestion():
    io = read_signature(sig([tensor([-1, -1, 3])], [tensor([-1])]))
    assert "shape" not in io.inputs["data"]
    assert ("io", "inputs", "data", "shape") in io.notes
    assert io.suggestions[("io", "inputs", "data", "shape")] == [{"name": "dim0", "min": 1, "max": 1}, 3]


def test_what_cannot_be_represented_is_an_error_naming_it():
    cases = {
        "dtype": sig([tensor([-1, 3], "object")], [tensor([-1])]),
        "doesn't start with -1": sig([tensor([3])], [tensor([-1])]),
        "mixes tensor and column": sig([tensor([-1, 3]), {"type": "double", "name": "x"}], [tensor([-1])]),
        "both named and unnamed": sig([{"type": "double", "name": "x"}, {"type": "double"}], [tensor([-1])]),
        "can't be made a ServeMI name": sig([tensor([-1, 3], name="***")], [tensor([-1])]),
        "both become 'a_b'": sig([tensor([-1, 3], name="a-b"), tensor([-1, 3], name="a b")], [tensor([-1])]),
        "column type 'binary'": sig([{"type": "binary", "name": "x"}], [tensor([-1])]),
        "2 unnamed": sig([tensor([-1, 3]), tensor([-1, 3])], [tensor([-1])]),
    }
    for fragment, signature in cases.items():
        io = read_signature(signature)
        assert any(fragment in e for e in io.errors), (fragment, io.errors)


def test_a_missing_signature_is_a_gap_for_inputs_and_outputs():
    io = read_signature(None)
    assert set(io.notes) == {("io", "inputs"), ("io", "outputs")}
    assert io.errors == [] and io.inputs is None


def test_parameter_types_and_an_unsupported_one():
    io = read_signature(
        sig(
            [tensor([-1, 1])],
            [tensor([-1])],
            [
                {"name": "n", "type": "long", "default": 2, "shape": None},
                {"name": "mode", "type": "string", "default": "a", "shape": None},
                {"name": "ws", "type": "double", "default": [1.0], "shape": [-1]},
                {"name": "when", "type": "datetime", "default": "2020-01-01", "shape": None},
            ],
        )
    )
    assert io.parameters["n"] == {"type": "integer", "default": 2}
    assert io.parameters["ws"] == {"type": "array", "items": {"type": "number"}, "default": [1.0]}
    assert any("io.parameters.when" in e for e in io.errors)
