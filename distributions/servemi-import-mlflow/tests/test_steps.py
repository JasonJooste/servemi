"""The steps module's conversion of what pyfunc returns (MVP-D-011): every output form, the mismatch
message, and the one-time log. ``load`` needs MLflow and is run by the end-to-end tests."""

from __future__ import annotations

import importlib.util
import logging
import types
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

BODY = Path(__file__).parents[1] / "src" / "servemi_import_mlflow" / "_runtime" / "steps.py"


def steps(**config):
    """A fresh copy of the steps module with ``CONFIG`` set."""
    spec = importlib.util.spec_from_file_location("steps_under_test", BODY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.CONFIG = {"output_form": "unknown", "parameters": [], **config}
    return module


TENSOR = {"predictions": {"kind": "tensor", "dtype": "float64", "mlflow": None}}
LIST = {"predictions": {"kind": "python", "mlflow": None}}
SEVERAL = {
    "score": {"kind": "tensor", "dtype": "float32", "mlflow": "score"},
    "label": {"kind": "python", "mlflow": "label"},
}


@pytest.mark.parametrize(
    ("raw", "form"),
    [
        (pd.DataFrame({"a": [1]}), "dataframe"),
        (pd.Series([1]), "series"),
        (np.array([1.0]), "ndarray"),
        (np.float64(1.0), "scalar"),
        (np.array(1.0), "scalar"),
        (2.5, "scalar"),
        ({"a": [1]}, "dict"),
        ([{"a": 1}], "records"),
        ([1, 2], "list"),
    ],
)
def test_the_observed_form(raw, form):
    assert steps().observed_form(raw) == form


@pytest.mark.parametrize(
    "raw",
    [
        np.array([1, 2]),
        [1, 2],
        pd.Series([1, 2]),
        pd.DataFrame({"x": [1, 2]}),
        {"x": [1, 2]},
    ],
)
def test_a_tensor_output_comes_from_any_single_column_form(raw):
    out = steps(outputs=TENSOR).postprocess(raw)
    # the form is converted, the dtype is the model's: io.casting decides in the IO class (MVP-D-057)
    assert out["predictions"].dtype == np.int64 and out["predictions"].tolist() == [1, 2]


def test_a_scalar_is_a_batch_of_one():
    assert steps(outputs=TENSOR).postprocess(3).get("predictions").tolist() == [3.0]


@pytest.mark.parametrize(
    "raw", [pd.Series([1.5, 2.5]), [1.5, 2.5], np.array([1.5, 2.5]), pd.DataFrame({"c": [1.5, 2.5]})]
)
def test_an_unnamed_column_output_is_a_python_list(raw):
    assert steps(outputs=LIST).postprocess(raw) == {"predictions": [1.5, 2.5]}


def test_several_outputs_come_from_a_dict_or_a_dataframe_by_column():
    frame = pd.DataFrame({"score": [1.0, 2.0], "label": ["a", "b"]})
    for raw in (frame, {"score": [1.0, 2.0], "label": ["a", "b"]}):
        out = steps(outputs=SEVERAL).postprocess(raw)
        # the form is converted, the dtype is not: io.casting decides in the IO class (MVP-D-057)
        assert out["score"].dtype == np.float64 and out["label"] == ["a", "b"]


def test_several_outputs_from_another_form_fail_naming_it():
    with pytest.raises(TypeError, match="returned ndarray, but the model has several outputs"):
        steps(outputs=SEVERAL).postprocess(np.array([1.0]))


def test_a_missing_column_fails_naming_it():
    with pytest.raises(ValueError, match="no column 'label'"):
        steps(outputs=SEVERAL).postprocess(pd.DataFrame({"score": [1.0]}))


def test_a_table_output_takes_a_dataframe_records_or_a_dict():
    table = {"out": {"kind": "table", "mlflow": None}}
    for raw in (pd.DataFrame({"a": [1]}), [{"a": 1}], {"a": [1]}):
        assert steps(outputs=table).postprocess(raw)["out"].to_dict("list") == {"a": [1]}
    with pytest.raises(TypeError, match="can't be the table 'out'"):
        steps(outputs=table).postprocess([1, 2])


def test_a_known_form_must_match_and_the_message_names_both():
    module = steps(outputs=TENSOR, output_form="dataframe")
    assert module.postprocess(pd.DataFrame({"a": [1.0]}))["predictions"].tolist() == [1.0]
    with pytest.raises(TypeError, match=r"MLflow model returned ndarray, expected dataframe \(output_form\)"):
        module.postprocess(np.array([1.0]))


def test_an_unknown_form_is_logged_once_per_process(caplog):
    module = steps(outputs=TENSOR)
    with caplog.at_level(logging.WARNING, logger="servemi"):
        module.postprocess(np.array([1.0]))
        module.postprocess(np.array([2.0]))
    lines = [r.getMessage() for r in caplog.records if "output form is unknown" in r.getMessage()]
    assert lines == ["MLflow output form is unknown; observed 'ndarray'; set output_form: ndarray to pin it"]


def test_preprocess_builds_what_pyfunc_takes():
    frame = pd.DataFrame({"a": [1]})
    ns = types.SimpleNamespace
    inputs = ns(left=np.zeros((1, 2)), right=np.ones((1, 2)), data=frame, values=["a", "b"])
    named = steps(
        inputs_form="named-tensors",
        input_names=["left", "right_side"],
        input_map={"left": "left", "right_side": "right"},
    )
    args, kwargs = named.preprocess(ns(left=inputs.left, right_side=inputs.right), ns())
    assert list(args[0]) == ["left", "right"] and kwargs == {}
    args, _ = steps(inputs_form="table", input_names=["data"]).preprocess(inputs, ns())
    assert args[0] is frame
    args, _ = steps(inputs_form="unnamed-tensor", input_names=["left"]).preprocess(inputs, ns())
    assert args[0] is inputs.left
    args, _ = steps(inputs_form="unnamed-column", input_names=["values"]).preprocess(inputs, ns())
    assert isinstance(args[0], pd.Series) and args[0].tolist() == ["a", "b"]
    _, kwargs = steps(inputs_form="table", input_names=["data"], parameters={"top_k": "Top-K"}).preprocess(
        inputs, ns(top_k=2)
    )
    assert kwargs == {"params": {"Top-K": 2}}
