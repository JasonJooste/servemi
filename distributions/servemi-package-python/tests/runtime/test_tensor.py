"""The tensor wire adapter, through the CLI: checks, errors, batching (R-FUNC-SPEC-007, -014)."""

from __future__ import annotations

import json


def request(x, bias, factor=2):
    return json.dumps({"inputs": {"x": x, "bias": bias}, "parameters": {"factor": factor}})


def tensor(shape, data, dtype="float32"):
    return {"dtype": dtype, "shape": shape, "data": data}


def test_predict(tensor):
    body = request(tensor_value([2, 2], [1, 2, 3, 4]), tensor_value([2], [0.5, 0.25]))
    run = tensor.cli("predict", stdin=body)
    assert run.returncode == 0, run.stderr.decode()
    assert json.loads(run.stdout) == {
        "outputs": {"y": {"dtype": "float32", "shape": [2, 2], "data": [2.5, 4.25, 6.5, 8.25]}}
    }


def tensor_value(shape, data, dtype="float32"):
    return {"dtype": dtype, "shape": shape, "data": data}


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
        "inputs.x.data": "expected 2 values for shape [1, 2], got 3"
    }
    assert errors(tensor.cli("predict", stdin=request(tensor_value([1, 2], [0, "a"]), bias))) == {
        "inputs.x.data[1]": 'expected a number, "NaN", "Infinity" or "-Infinity"'
    }


def test_non_finite_numbers_are_text_in_both_directions(tensor):
    body = request(tensor_value([1, 2], ["NaN", "Infinity"]), tensor_value([2], [0, 0]))
    run = tensor.cli("predict", stdin=body)
    assert run.returncode == 0, run.stderr.decode()
    assert json.loads(run.stdout)["outputs"]["y"]["data"] == ["NaN", "Infinity"]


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
    model = module.RtTensor()
    inputs = module.Inputs(x=np.ones((2, 2), dtype=np.float32), bias=np.zeros(2, dtype=np.float32))
    outputs = model.predict(inputs, module.Params(factor=3))
    assert outputs.y.dtype == np.float32 and outputs.y.tolist() == [[3.0, 3.0], [3.0, 3.0]]


def test_a_number_is_a_zero_dimension_tensor():
    """A model that returns one number for a scalar output (a numpy float, say) is accepted."""
    import numpy as np

    from servemi_package_python._runtime._wire_tensor import WireTensor

    scalar = WireTensor("float64", ())
    assert scalar.validate(np.float64(2.5)).shape == ()
    assert scalar.validate(3).tolist() == 3.0
    assert WireTensor("float64", (2,)).validate([1.0, 2.0]).shape == (2,)
