"""Smaller rules of the spec that aren't worth a corpus case each."""

import pytest

from servemi_spec import SpecError, classify_source, is_development_source, validate_spec_data
from servemi_spec.models import check_python_specifier


@pytest.mark.parametrize(
    "source", ["/data/w.npy", "relative/w.npy", "file:///data/w.npy", "http://localhost:5000/w", "http://127.0.0.1/w",
              "http://127.1.2.3/w", "http://[::1]:5000/w"],
)  # fmt: skip
def test_development_sources(source):
    assert classify_source(source) == "development" and is_development_source(source)


@pytest.mark.parametrize(
    "source", ["https://example.org/w.npy", "https://huggingface.co/o/r/resolve/abc/m.safetensors"]
)
def test_upstream_sources(source):
    assert classify_source(source) == "https" and not is_development_source(source)


def test_bundled_source():
    assert classify_source("bundled") == "bundled"


@pytest.mark.parametrize(
    "source", ["http://localhost.example.org/w", "http://10.0.0.1/w", "http://example.org/w", "file://", "https://", "", "  "]
)  # fmt: skip
def test_sources_that_are_not_allowed(source):
    with pytest.raises(ValueError):
        classify_source(source)


@pytest.mark.parametrize(
    "specifier", [">=3.11", "~=3.12", ">=3.11,<3.14", "==3.12.*", ">=3.11.4", ">=3.12", "==3.15.*"]
)
def test_python_ranges_that_are_fine(specifier):
    assert check_python_specifier(specifier) == specifier


@pytest.mark.parametrize(
    "specifier",
    [">=3.10", "==3.10.*", ">=3.8", "<3.12", ">=2.7", "", "==3.9", ">=3.16", "!=3.11.*,<3.12", "<=3.13"],
)
def test_python_ranges_that_are_not(specifier):
    with pytest.raises(ValueError):
        check_python_specifier(specifier)


def test_an_input_and_a_parameter_may_share_a_name(knn):
    knn["io"]["parameters"]["features"] = {"type": "integer", "default": 1}
    spec = validate_spec_data(knn)
    assert "features" in spec.io.inputs and "features" in spec.io.parameters


def test_there_is_no_field_for_vram_or_ram(knn):
    knn["environment"]["vram"] = 8
    with pytest.raises(SpecError) as caught:
        validate_spec_data(knn)
    assert caught.value.errors == ["environment.vram: unknown field"]


def test_description_is_accepted_on_every_kind_of_field(corpus_data):
    data = corpus_data("table-model")
    text = "Some description."
    data["io"]["inputs"]["customers"]["description"] = text
    data["io"]["inputs"]["customers"]["columns"]["age"]["description"] = text
    data["io"]["outputs"]["score"]["description"] = text
    data["model"]["inference_args"]["n_jobs"] = {"type": "integer", "default": 1, "description": text}
    data["io"]["parameters"]["threshold"] = {"type": "number", "default": 0.5, "description": text}
    data["$defs"]["Rec"] = {
        "type": "object",
        "properties": {"a": {"type": "integer", "description": text}},
        "required": ["a"],
        "additionalProperties": False,
    }
    data["examples"][0]["request"]["parameters"] = {}
    validate_spec_data(data)
    del data["io"]["outputs"]["score"]["description"]
    validate_spec_data(data)  # a missing description fails nothing


def test_a_thousand_character_description_is_the_limit(knn):
    knn["io"]["inputs"]["features"]["description"] = "x" * 1000
    validate_spec_data(knn)
    knn["io"]["inputs"]["features"]["description"] = "x" * 1001
    with pytest.raises(SpecError):
        validate_spec_data(knn)


def test_every_device_can_only_be_cpu_in_the_mvp(knn):
    knn["environment"]["devices"] = ["cpu", "cpu"]
    with pytest.raises(SpecError, match="must be unique"):
        validate_spec_data(knn)


def test_not_a_mapping_at_the_top():
    with pytest.raises(SpecError):
        validate_spec_data([1, 2])
    with pytest.raises(SpecError):
        validate_spec_data(None)


def test_tolerance_accepts_ints_and_floats_but_not_booleans(knn):
    knn["examples"][0]["tolerance"] = {"atol": 1, "rtol": 0.5}
    validate_spec_data(knn)
    knn["examples"][0]["tolerance"] = {"atol": True, "rtol": 0}
    with pytest.raises(SpecError, match="examples\\[0\\].tolerance.atol: wrong type"):
        validate_spec_data(knn)
