"""The generated docstrings (R-INT-026): content, and the call examples run as doctests."""

from __future__ import annotations

import doctest
import inspect

import pytest


def documented(module):
    """The objects R-INT-026 names, by name."""
    return {
        "Model": module.Model,
        "predict": module.Model.predict,
        "predict_batch": module.Model.predict_batch,
        "from_env": module.Model.from_env,
        "Inputs": module.Inputs,
        "Params": module.Params,
        "Outputs": module.Outputs,
    }


def run_doctests(obj, monkeypatch, env):
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    finder = doctest.DocTestFinder(recurse=False)
    runner = doctest.DocTestRunner(optionflags=doctest.ELLIPSIS | doctest.NORMALIZE_WHITESPACE)
    tests = [t for t in finder.find(obj, name="doc", globs={}) if t.examples]
    assert tests, "the docstring has no example"
    for test in tests:
        runner.run(test)
    return runner.summarize(verbose=False)


@pytest.mark.parametrize("fixture", ["echo", "tensor", "table"])
def test_every_documented_object_has_its_docstring(fixture, request):
    built = request.getfixturevalue(fixture)
    objects = documented(built.load())
    description = "A test model."
    for name in ("Model", "predict", "predict_batch", "from_env"):
        assert description in inspect.getdoc(objects[name]), name
    model = inspect.getdoc(objects["Model"])
    assert "Model card" in model and "README" in model  # the pointer is on the class only
    for name in ("predict", "predict_batch", "from_env", "Inputs", "Params", "Outputs"):
        assert "Model card" not in inspect.getdoc(objects[name]), name
    for name in ("Model", "predict", "predict_batch"):
        assert "Batching:" in inspect.getdoc(objects[name])
        assert "(one without a default must be given)" not in inspect.getdoc(objects[name])
    for name in ("Inputs", "Params", "Outputs"):
        text = inspect.getdoc(objects[name])
        assert description in text and "Batching:" in text, name
    assert inspect.getdoc(objects["Inputs"]).count("- ``") >= 1
    assert "Outputs:" in inspect.getdoc(objects["Outputs"])


def test_the_docstrings_name_fields_kinds_types_shapes_bounds_and_defaults(tensor):
    objects = documented(tensor.load())
    inputs = inspect.getdoc(objects["Inputs"])
    assert "``x`` (tensor, float32, shape [n (1..4), 2])" in inputs
    assert "``bias`` (tensor, float32, shape [2])" in inputs
    params = inspect.getdoc(objects["Params"])
    assert "``factor`` (python, number, default 2)" in params


def test_the_python_kind_docstrings_show_bounds_and_descriptions(echo):
    objects = documented(echo.load())
    assert "``text`` (python, string)" in inspect.getdoc(objects["Inputs"])
    params = inspect.getdoc(objects["Params"])
    assert "``times`` (python, integer, minimum 1, default 1)" in params
    assert "``echo`` (python, string)" in inspect.getdoc(objects["Outputs"])


def test_the_batching_note_follows_the_spec(tensor, tensor_batched):
    assert "takes one item at a time" in inspect.getdoc(documented(tensor.load())["predict"])
    batched = documented(tensor_batched.load())
    assert "takes batches" in inspect.getdoc(batched["predict"])
    tensor_batched.cleanup()


# the echo model prints to stdout on purpose, which a doctest would see: it is checked as text below
@pytest.mark.parametrize("fixture", ["tensor", "table"])
@pytest.mark.parametrize("name", ["Model", "predict", "predict_batch"])
def test_the_call_example_runs_against_the_model(fixture, name, request, monkeypatch):
    built = request.getfixturevalue(fixture)
    objects = documented(built.load())
    failed, attempted = run_doctests(objects[name], monkeypatch, built.env)
    assert attempted > 0 and failed == 0


def test_the_python_kind_example_is_the_first_example_of_the_spec(echo):
    text = inspect.getdoc(documented(echo.load())["predict"])
    assert '>>> inputs = Inputs.model_validate_json(\'{"text": "ab"}\')' in text.replace("\\", "")
    assert ">>> outputs = model.predict(inputs, Params(times=2))" in text
    assert ">>> sorted(outputs.model_dump())\n['echo', 'length']" in text


def test_a_spec_without_an_inline_example_gets_a_skipped_template(table):
    objects = documented(table.load())
    text = inspect.getdoc(objects["predict_batch"])
    assert "# doctest: +SKIP" in text
