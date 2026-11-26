"""R-FUNC-SPEC-001: every corpus spec loads and round-trips through YAML and JSON unchanged."""

import json

from servemi_spec import (
    SPEC_HEADER,
    dump_spec_json,
    dump_spec_yaml,
    load_spec_file,
    load_spec_json,
    load_spec_yaml,
    spec_data,
)
from servemi_spec._runtime.yamlconf import load_yaml_file, to_plain


def test_corpus_spec_is_valid(valid_path):
    spec = load_spec_file(valid_path)
    assert spec.servemi_spec == "0"


def test_yaml_roundtrip_is_unchanged(valid_path):
    original = to_plain(load_yaml_file(valid_path))
    spec = load_spec_file(valid_path)
    assert spec_data(spec) == original
    again = load_spec_yaml(dump_spec_yaml(spec))
    assert spec_data(again) == original
    assert dump_spec_yaml(again) == dump_spec_yaml(spec)


def test_json_roundtrip_is_unchanged(valid_path):
    original = to_plain(load_yaml_file(valid_path))
    spec = load_spec_file(valid_path)
    text = dump_spec_json(spec)
    assert json.loads(text) == original
    assert spec_data(load_spec_json(text)) == original


def test_dump_starts_with_the_header_and_follows_the_field_order(valid_path):
    text = dump_spec_yaml(load_spec_file(valid_path))
    assert text.startswith(SPEC_HEADER + "\n")
    top = [line.split(":")[0] for line in text.splitlines() if line and line[0] not in " #-"]
    expected = ["servemi_spec", "metadata", "environment", "artifacts", "model", "$defs", "io", "examples"]
    assert top == expected


def test_dump_style_matches_the_design_example(valid_path):
    if valid_path.stem != "knn-model":
        return
    text = dump_spec_yaml(load_spec_file(valid_path))
    assert "  devices: [cpu]\n" in text
    assert "  authors:\n    - name: Ada Example\n      email: ada@example.org\n" in text
    assert "    required: [label, distance]\n" in text


def test_a_json_path_is_rejected_by_the_file_loader(tmp_path):
    import pytest

    from servemi_spec import SpecError

    path = tmp_path / "spec.json"
    path.write_text("{}")
    with pytest.raises(SpecError, match="spec files are YAML"):
        load_spec_file(path)


def test_spec_name(corpus_data):
    from servemi_spec import validate_spec_data

    assert validate_spec_data(corpus_data("knn-model")).name == "knn-model"
    assert validate_spec_data(corpus_data("table-model")).name == "table-model-cpu"
