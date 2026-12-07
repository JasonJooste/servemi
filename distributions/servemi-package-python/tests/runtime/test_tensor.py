"""The tensor wire adapter, through the CLI: checks, errors, batching (R-FUNC-SPEC-007, -014)."""

from __future__ import annotations

import json


def request(x, bias, factor=2):
    return json.dumps({"inputs": {"x": x, "bias": bias}, "parameters": {"factor": factor}})


def nested(shape, data):
    """Flat row-major ``data`` nested as ``shape`` says (the wire form's ``value``)."""
    if not shape:
        return data[0] if isinstance(data, list) and len(data) == 1 else data
    if len(shape) == 1 or not isinstance(data, list):
        return data
    step = len(data) // shape[0] if shape[0] else 0
    return [nested(shape[1:], data[i * step : (i + 1) * step]) for i in range(shape[0])]


def tensor(shape, data, dtype="float32"):
    return {"type": "numpy", "dtype": dtype, "shape": shape, "value": nested(shape, data)}


def test_predict(tensor):
    body = request(tensor_value([2, 2], [1, 2, 3, 4]), tensor_value([2], [0.5, 0.25]))
    run = tensor.cli("predict", stdin=body)
    assert run.returncode == 0, run.stderr.decode()
    assert json.loads(run.stdout) == {
        "outputs": {
            "y": {"type": "numpy", "dtype": "float32", "shape": [2, 2], "value": [[2.5, 4.25], [6.5, 8.25]]}
        }
    }


def tensor_value(shape, data, dtype="float32"):
    return {"type": "numpy", "dtype": dtype, "shape": shape, "value": nested(shape, data)}


def errors(run):
    assert run.returncode == 2, run.stderr.decode()
    return {e["path"]: e["message"] for e in json.loads(run.stdout)["error"]["errors"]}


def test_a_dimension_outside_its_bounds_names_the_dimension(tensor):
    body = request(tensor_value([5, 2], [0] * 10), tensor_value([2], [0, 0]))
    found = errors(tensor.cli("predict", stdin=body))
    assert found == {"inputs.x.shape[0]": "dimension 'n' is 5, expected 1 to 4"}


def test_a_fixed_dimension_must_match(tensor):
    body = request(tensor_value([1, 3], [0] * 3), tensor_value([2], [0, 0]))
    assert errors(tensor.cli("predict", stdin=body)) == {"inputs.x.shape[1]": "expected 2, got 3"}


def test_wrong_rank_dtype_and_data_length(tensor):
    bias = tensor_value([2], [0, 0])
    assert "inputs.x.shape" in errors(tensor.cli("predict", stdin=request(tensor_value([2], [0, 0]), bias)))
    assert errors(tensor.cli("predict", stdin=request(tensor_value([1, 2], [0, 0], "float64"), bias))) == {
        "inputs.x.dtype": "expected float32, got 'float64'"
    }
    assert errors(tensor.cli("predict", stdin=request(tensor_value([1, 2], [0, 0, 0]), bias))) == {
        "inputs.x.value[0]": "expected 2 items, as shape says, got 3"
    }
    assert errors(tensor.cli("predict", stdin=request(tensor_value([1, 2], [0, "a"]), bias))) == {
        "inputs.x.value[0][1]": 'expected a number, "NaN", "Infinity" or "-Infinity"'
    }


def test_non_finite_numbers_are_text_in_both_directions(tensor):
    body = request(tensor_value([1, 2], ["NaN", "Infinity"]), tensor_value([2], [0, 0]))
    run = tensor.cli("predict", stdin=body)
    assert run.returncode == 0, run.stderr.decode()
    assert json.loads(run.stdout)["outputs"]["y"]["value"] == [["NaN", "Infinity"]]


def test_bare_nan_is_refused(tensor):
    run = tensor.cli("predict", stdin='{"inputs": {"x": NaN}}')
    assert run.returncode == 2


def test_unknown_keys_are_refused(tensor):
    body = request(tensor_value([1, 2], [0, 0]), tensor_value([2], [0, 0]))
    bad = json.loads(body)
    bad["extra"] = 1
    bad["inputs"]["x"]["units"] = "m"
    found = errors(tensor.cli("predict", stdin=json.dumps(bad)))
    assert "extra" in found and "inputs.x.units" in found


def test_a_batch_of_a_model_that_is_not_batched_loops(tensor):
    body = json.dumps(
        {
            "inputs": {
                "x": tensor_value([3, 1, 2], [1, 2, 3, 4, 5, 6]),
                "bias": tensor_value([3, 2], [0, 0, 1, 1, 2, 2]),
            },
            "parameters": {"factor": 1},
        }
    )
    run = tensor.cli("predict", "--batch", stdin=body)
    assert run.returncode == 0, run.stderr.decode()
    assert json.loads(run.stdout)["outputs"]["y"] == tensor_value([3, 1, 2], [1, 2, 4, 5, 7, 8])


def test_a_single_item_of_a_batched_model_is_a_batch_of_one(tensor_batched):
    body = request(tensor_value([2, 2], [1, 2, 3, 4]), tensor_value([2], [0.5, 0.25]))
    run = tensor_batched.cli("predict", stdin=body)
    assert run.returncode == 0, run.stderr.decode()
    assert json.loads(run.stdout)["outputs"]["y"] == tensor_value([2, 2], [2.5, 4.25, 6.5, 8.25])


def test_a_batch_of_a_batched_model_is_passed_whole(tensor_batched):
    body = json.dumps(
        {
            "inputs": {
                "x": tensor_value([2, 1, 2], [1, 2, 3, 4]),
                "bias": tensor_value([2, 2], [0, 0, 1, 1]),
            },
            "parameters": {"factor": 1},
        }
    )
    run = tensor_batched.cli("predict", "--batch", stdin=body)
    assert run.returncode == 0, run.stderr.decode()
    assert json.loads(run.stdout)["outputs"]["y"] == tensor_value([2, 1, 2], [1, 2, 4, 5])


def test_batch_sizes_must_agree(tensor):
    body = json.dumps(
        {
            "inputs": {"x": tensor_value([3, 1, 2], [0] * 6), "bias": tensor_value([2, 2], [0] * 4)},
            "parameters": {},
        }
    )
    run = tensor.cli("predict", "--batch", stdin=body)
    assert run.returncode == 2
    assert "batch sizes differ (x: 3, bias: 2)" in json.loads(run.stdout)["error"]["message"]


def test_the_examples_pass(tensor, tensor_batched):
    assert tensor.cli("test").stdout.decode().splitlines() == ["PASS points"]
    assert tensor_batched.cli("test").stdout.decode().splitlines() == ["PASS points"]


def test_the_python_api_takes_arrays(tensor):
    import numpy as np

    module = tensor.load()
    model = module.Model()
    inputs = module.Inputs(x=np.ones((2, 2), dtype=np.float32), bias=np.zeros(2, dtype=np.float32))
    outputs = model.predict(inputs, module.Params(factor=3))
    assert outputs.y.dtype == np.float32 and outputs.y.tolist() == [[3.0, 3.0], [3.0, 3.0]]


def test_a_number_is_a_zero_dimension_tensor():
    """A model that returns one number for a scalar output (a numpy float, say) is accepted."""
    import numpy as np

    from servemi_inference_runtime import Tensor

    scalar = Tensor("float64", ())
    assert scalar.validate(np.float64(2.5)).shape == ()
    assert scalar.validate(3).tolist() == 3.0
    assert Tensor("float64", (2,)).validate([1.0, 2.0]).shape == (2,)
    assert Tensor("float64", (), casting="exact").validate(np.float64(2.5)).shape == ()


def test_safe_casting_widens_and_refuses_what_loses_precision():
    import numpy as np
    import pytest
    from pydantic_core import PydanticCustomError

    from servemi_inference_runtime import Tensor

    tensor = Tensor("float64", (2,))
    assert tensor.validate(np.array([1, 2], dtype=np.int32)).dtype == np.float64
    assert tensor.validate([1.5, 2.5]).dtype == np.float64
    with pytest.raises(PydanticCustomError, match="can't be cast safely"):
        Tensor("float32", (2,)).validate(np.array([1.0, 2.0]))  # float64 to float32 loses precision
    with pytest.raises(PydanticCustomError, match="expected an array"):
        tensor.validate("12")
    with pytest.raises(PydanticCustomError, match="never cast to a number"):
        tensor.validate(np.array([True, False]))  # numpy calls it safe; ServeMI's rule doesn't (MVP-D-057)
    assert Tensor("bool", (2,)).validate([True, False]).dtype == np.bool_


def test_exact_casting_takes_only_arrays_of_the_declared_dtype():
    import numpy as np
    import pytest
    from pydantic_core import PydanticCustomError

    from servemi_inference_runtime import Tensor

    tensor = Tensor("float32", (2,), casting="exact")
    array = np.array([1, 2], dtype=np.float32)
    assert tensor.validate(array) is array
    with pytest.raises(PydanticCustomError, match="io.casting is exact"):
        tensor.validate(np.array([1, 2], dtype=np.int8))
    with pytest.raises(PydanticCustomError, match="io.casting is exact"):
        tensor.validate([1.0, 2.0])


def test_the_json_form_is_numpydantics_round_trip_form():
    import json
    from typing import Annotated

    import numpy as np
    from pydantic import BaseModel

    from servemi_inference_runtime import Dim, Tensor

    class M(BaseModel):
        x: Annotated[np.ndarray, Tensor("float32", (Dim("n", 1, 3), 2))]

    text = '{"x": {"type": "numpy", "dtype": "float32", "shape": [2, 2], "value": [[1, 2], [3, "NaN"]]}}'
    m = M.model_validate_json(text)
    assert m.x.shape == (2, 2) and np.isnan(m.x[1, 1])
    assert isinstance(m.model_dump()["x"], np.ndarray)  # the Python form is the array itself
    dumped = json.loads(M(x=np.ones((1, 2), dtype=np.float32)).model_dump_json())
    assert dumped == {"x": {"type": "numpy", "dtype": "float32", "shape": [1, 2], "value": [[1.0, 1.0]]}}
    for bad in (
        '{"x": {"type": "numpy", "dtype": "float32", "shape": [1, 2], "value": [1, 2]}}',
        '{"x": {"dtype": "float32", "shape": [1, 2], "value": [[1, 2]]}}',
        '{"x": {"type": "numpy", "dtype": "float32", "shape": [1, 2], "data": [1, 2]}}',
    ):
        import pytest
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            M.model_validate_json(bad)
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        M(x={"type": "numpy", "dtype": "float32", "shape": [1, 2], "value": [[1, 2]]})  # not in Python
