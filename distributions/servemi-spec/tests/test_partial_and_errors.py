"""PartialSpec (paths only), R-INT-004's error format and R-FUNC-SPEC-003's version message."""

import pytest
from pydantic import ValidationError

from servemi_spec import PartialSpec, SpecError, field_path, validate_spec_data


def test_partial_accepts_any_existing_path_and_no_values_are_checked():
    PartialSpec.model_validate({})
    PartialSpec.model_validate(
        {"metadata": {"name": 5}, "io": {"inputs": {"anything": {"dtype": "nope", "kind": 3}}}}
    )
    PartialSpec.model_validate(
        {"$defs": {"A": {"type": "object"}}, "examples": [{"name": "x"}, {"request": {}}]}
    )
    PartialSpec.model_validate(
        {"environment": {"system": {"apt": "x"}}, "artifacts": {"w": {"files": {"a": {"size": 1}}}}}
    )


@pytest.mark.parametrize(
    ("data", "path"),
    [
        ({"metadat": {}}, "metadat"),
        ({"metadata": {"nme": "x"}}, "metadata.nme"),
        ({"io": {"inputs": {"x": {"colour": "red"}}}}, "io.inputs.x.colour"),
        ({"examples": [{"nme": "x"}]}, "examples[0].nme"),
        ({"environment": {"system": {"pip": []}}}, "environment.system.pip"),
        ({"integrity": {"hash": "x"}}, "integrity.hash"),
    ],
)
def test_partial_rejects_an_unknown_path_naming_it(data, path):
    with pytest.raises(ValidationError) as caught:
        PartialSpec.model_validate(data)
    assert field_path(caught.value.errors()[0]["loc"]) == path


def test_field_path_form():
    assert field_path(("io", "inputs", "image", "shape", 1, "max")) == "io.inputs.image.shape[1].max"
    assert field_path(()) == "(document)"
    assert field_path(("a", 0, 1)) == "a[0][1]"


# R-INT-004: a wrong type, a missing field, an unknown field and an out-of-range value, each naming
# the full path with the expected type or value.
@pytest.mark.parametrize(
    ("change", "line"),
    [
        (lambda d: d["io"]["inputs"]["features"]["shape"].__setitem__(1, "four"),
         "io.inputs.features.shape[1]: wrong type: got a string (expected an integer or a {name, min, max} mapping)"),
        (lambda d: d["io"]["inputs"]["features"]["shape"][0].__delitem__("max"),
         "io.inputs.features.shape[0].max: field required"),
        (lambda d: d["io"]["inputs"]["features"]["shape"][0].__setitem__("step", 2),
         "io.inputs.features.shape[0].step: unknown field"),
        (lambda d: d["io"]["inputs"]["features"]["shape"][0].__setitem__("max", 0),
         "io.inputs.features.shape[0].max: 0 is out of range (expected at least 1)"),
        (lambda d: d["metadata"].__setitem__("name", 5),
         "metadata.name: wrong type: got an integer (expected a string)"),
    ],
)  # fmt: skip
def test_error_format(change, line, knn):
    change(knn)
    with pytest.raises(SpecError) as caught:
        validate_spec_data(knn)
    assert line in caught.value.errors


def test_all_errors_are_reported_at_once(knn):
    knn["metadata"]["name"] = "Bad"
    knn["environment"]["python"] = ">=3.9"
    knn["io"]["batched"] = "no"
    with pytest.raises(SpecError) as caught:
        validate_spec_data(knn)
    assert [line.split(":")[0] for line in caught.value.errors] == [
        "metadata.name",
        "environment.python",
        "io.batched",
    ]
    assert str(caught.value).count("\n") == 2


def test_the_version_error_is_reported_alone_and_first(knn):
    knn["servemi_spec"] = "1"
    knn["metadata"]["name"] = "Bad"
    with pytest.raises(SpecError) as caught:
        validate_spec_data(knn)
    assert caught.value.errors == ["servemi_spec: this ServeMI reads spec version 0; re-import the model"]
