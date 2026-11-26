"""Strict YAML 1.2 (MVP-D-003): R-FUNC-SPEC-001."""

import pytest

from servemi_spec._runtime.yamlconf import Replace, YamlError, dump_yaml, load_yaml, to_plain


def test_yaml_12_core_schema():
    data = load_yaml("a: yes\nb: no\nc: 1e-2\nd: 2026-11-26\ne: 2026-11-26T10:02:11Z\nf: ~\ng: 0x1F\n")
    assert data == {
        "a": "yes",
        "b": "no",
        "c": 0.01,
        "d": "2026-11-26",
        "e": "2026-11-26T10:02:11Z",
        "f": None,
        "g": 31,
    }


def test_duplicate_keys_fail_naming_the_key_and_line():
    with pytest.raises(YamlError, match=r'line 4.*duplicate key "a"'):
        load_yaml("x: 1\nb:\n  a: 1\n  a: 2\n")


def test_unknown_tags_fail():
    with pytest.raises(YamlError, match="!foo"):
        load_yaml("a: !foo 3\n")


def test_python_object_tags_fail():
    with pytest.raises(YamlError):
        load_yaml("a: !!python/object/apply:os.system ['echo hi']\n")


def test_replace_tag_marks_a_mapping():
    data = load_yaml("a: !replace {x: 1}\nb: {y: 2}\n")
    assert isinstance(data["a"], Replace) and data["a"] == {"x": 1}
    assert not isinstance(data["b"], Replace)
    assert type(to_plain(data)["a"]) is Replace


def test_replace_needs_a_mapping():
    with pytest.raises(YamlError, match="!replace applies to a mapping"):
        load_yaml("a: !replace [1]\n")


def test_syntax_errors_are_yaml_errors_with_the_source():
    with pytest.raises(YamlError, match=r"spec\.yaml: line 2"):
        load_yaml("a: [1, 2\n", source="spec.yaml")


def test_dump_is_block_style_with_flow_lists_of_scalars():
    text = dump_yaml({"a": [1, "x", None], "b": [{"c": 1}], "d": {}, "e": []})
    assert text == "a: [1, x, null]\nb:\n  - c: 1\nd: {}\ne: []\n"


def test_dump_quotes_what_other_yaml_readers_would_misread():
    text = dump_yaml({"v": "1.10", "n": "no", "z": "0", "t": "true"})
    assert load_yaml(text) == {"v": "1.10", "n": "no", "z": "0", "t": "true"}
    assert '"no"' in text  # YAML 1.1 readers take a bare no as false


def test_dump_keeps_mapping_order_and_unicode_and_long_lines():
    data = {"z": 1, "a": 2, "s": "üñí", "long": "x" * 500}
    text = dump_yaml(data)
    assert list(load_yaml(text)) == ["z", "a", "s", "long"]
    assert "\n" not in text.split("long: ")[1].rstrip("\n")


def test_dump_roundtrips_replace():
    data = {"a": Replace({"b": [1, 2]})}
    assert "!replace" in dump_yaml(data)
    assert isinstance(load_yaml(dump_yaml(data))["a"], Replace)
