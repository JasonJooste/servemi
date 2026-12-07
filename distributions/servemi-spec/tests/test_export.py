"""R-FUNC-SPEC-017: the JSON Schema export, checked with an independent validator (jsonschema)."""

import copy

import pytest
from jsonschema import Draft202012Validator

from servemi_spec import export_json_schema, load_spec_file
from servemi_spec.jsonvalid import validate as lite_validate
from servemi_spec.models import is_file_ref


def inline_requests(spec):
    """Each example's request and response document, for the examples without files."""
    for example in spec.examples:
        values = list(example.request.inputs.values())
        if any(is_file_ref(v) for v in values):
            continue
        request = {"inputs": example.request.inputs}
        if example.request.parameters:
            request["parameters"] = example.request.parameters
        response = None
        if example.response is not None and not any(
            is_file_ref(v) for v in example.response.outputs.values()
        ):
            response = {"outputs": example.response.outputs}
        yield example.name, request, response


@pytest.mark.parametrize("form", ["single", "batch"])
def test_exports_are_valid_draft_2020_12(valid_path, form):
    exported = export_json_schema(load_spec_file(valid_path), form=form)
    assert set(exported) == {"request", "response"}
    for schema in exported.values():
        Draft202012Validator.check_schema(schema)
        assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"


def test_the_export_validates_the_reference_examples(valid_path):
    spec = load_spec_file(valid_path)
    exported = export_json_schema(spec, form="single")
    request_validator = Draft202012Validator(exported["request"])
    response_validator = Draft202012Validator(exported["response"])
    seen = 0
    for name, request, response in inline_requests(spec):
        assert not list(request_validator.iter_errors(request)), name
        if response is not None:
            assert not list(response_validator.iter_errors(response)), name
        seen += 1
    assert seen or valid_path.stem == "knn-model"  # knn's second example is a file


def test_export_rejects_what_the_wire_format_forbids(corpus_data):
    spec = load_spec_file(__import__("pathlib").Path(__file__).parent / "corpus" / "valid" / "knn-model.yaml")
    validator = Draft202012Validator(export_json_schema(spec, form="single")["request"])
    good = {
        "wire_format": "1",
        "inputs": {
            "features": {"type": "numpy", "dtype": "float32", "shape": [2, 4], "value": [[0.0] * 4] * 2}
        },
        "parameters": {"top_k": 2},
    }
    assert not list(validator.iter_errors(good))
    for label, mutate in {
        "wire format 2": lambda d: d.update(wire_format="2"),
        "unknown key": lambda d: d.update(extra=1),
        "no inputs": lambda d: d.pop("inputs"),
        "unknown input": lambda d: d["inputs"].update(other={}),
        "wrong dtype": lambda d: d["inputs"]["features"].update(dtype="float64"),
        "wrong fixed dim": lambda d: d["inputs"]["features"].update(shape=[2, 3]),
        "dim above max": lambda d: d["inputs"]["features"].update(shape=[9, 4]),
        "string data": lambda d: d["inputs"]["features"].update(value=[["a"] * 4] * 2),
        "flat value": lambda d: d["inputs"]["features"].update(value=[0.0] * 8),
        "no type": lambda d: d["inputs"]["features"].pop("type"),
        "parameter out of range": lambda d: d["parameters"].update(top_k=0),
        "unknown parameter": lambda d: d["parameters"].update(k=1),
    }.items():
        document = copy.deepcopy(good)
        mutate(document)
        assert list(validator.iter_errors(document)), label


def test_batch_form_adds_the_batch_dimension_and_a_list(corpus_data):
    from servemi_spec import validate_spec_data

    spec = validate_spec_data(corpus_data("knn-model"))
    request = Draft202012Validator(export_json_schema(spec, form="batch")["request"])
    batch = {
        "inputs": {
            "features": {
                "type": "numpy",
                "dtype": "float32",
                "shape": [3, 2, 4],
                "value": [[[0.0] * 4] * 2] * 3,
            }
        }
    }
    assert not list(request.iter_errors(batch))
    single_shape = {
        "inputs": {
            "features": {"type": "numpy", "dtype": "float32", "shape": [2, 4], "value": [[0.0] * 4] * 2}
        }
    }
    assert list(request.iter_errors(single_shape))
    response = Draft202012Validator(export_json_schema(spec, form="batch")["response"])
    assert not list(
        response.iter_errors({"outputs": {"neighbours": [[{"label": "a", "distance": 1.0}], []]}})
    )
    assert list(response.iter_errors({"outputs": {"neighbours": [{"label": "a", "distance": 1.0}]}}))


def test_table_rows_and_non_finite_floats(corpus_data):
    from servemi_spec import validate_spec_data

    spec = validate_spec_data(corpus_data("table-model"))
    exported = export_json_schema(spec, form="single")
    request = Draft202012Validator(exported["request"])
    row = {
        "age": 31, "city": None, "sepal length (cm)": "NaN", "seen": "2026-11-26",
        "updated": "2026-11-26T10:02:11+00:00", "active": True,
    }  # fmt: skip
    assert not list(request.iter_errors({"inputs": {"customers": row}}))
    assert list(request.iter_errors({"inputs": {"customers": {**row, "extra": 1}}}))
    assert list(request.iter_errors({"inputs": {"customers": {k: v for k, v in row.items() if k != "age"}}}))
    batch = Draft202012Validator(export_json_schema(spec, form="batch")["request"])
    assert not list(batch.iter_errors({"inputs": {"customers": [row, row]}}))
    assert list(batch.iter_errors({"inputs": {"customers": row}}))


def test_our_small_validator_agrees_with_jsonschema(valid_path):
    """The checks at load time use jsonvalid; it must give jsonschema's answer on the same documents."""
    spec = load_spec_file(valid_path)
    for form in ("single", "batch"):
        exported = export_json_schema(spec, form=form)
        for side in ("request", "response"):
            schema = exported[side]
            reference = Draft202012Validator(schema)
            documents = [{}, {"inputs": {}}, {"outputs": {}}, {"wire_format": "9"}, {"inputs": 1}]
            for _, request, response in inline_requests(spec):
                documents.append(request if side == "request" else response or {})
            for document in documents:
                ours = lite_validate(document, schema, defs=schema.get("$defs", {}))
                assert bool(ours) == bool(list(reference.iter_errors(document))), (side, document, ours)
