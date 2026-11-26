"""The level loader of yamlconf.py: R-FUNC-IMP-010 (merge rule), R-FUNC-IMP-012 (env), R-INT-005 (flags)."""

import pytest

from servemi_spec._runtime.yamlconf import (
    Assignment,
    Level,
    LevelError,
    Replace,
    assignments_from_env,
    assignments_from_flags,
    assignments_from_mapping,
    format_path,
    load_yaml,
    merge_levels,
    parse_path,
)


def file_level(text, name="file"):
    return Level(name, assignments_from_mapping(load_yaml(text), f"file:{name}"))


def merged(*levels):
    return merge_levels(levels)


def test_paths_round_trip():
    assert parse_path("io.inputs.image.shape[1].max") == ("io", "inputs", "image", "shape", 1, "max")
    assert format_path(("io", "shape", 1, "max")) == "io.shape[1].max"
    assert format_path(()) == "(document)"
    assert parse_path("a[0][1].b") == ("a", 0, 1, "b")
    for bad in ("", "a..b", "a[x]", "[0]a", "a[0", ".a", "a.", "a[0]b"):
        with pytest.raises(ValueError):
            parse_path(bad)


def test_a_mapping_means_its_leaf_assignments():
    items = assignments_from_mapping(load_yaml("a: {b: 1, c: {d: [1, 2], e: null}}\nf: x\n"), "file:x")
    assert [(item.path, item.value) for item in items] == [
        (("a", "b"), 1),
        (("a", "c", "d"), [1, 2]),
        (("a", "c", "e"), None),
        (("f",), "x"),
    ]
    assert {item.origin for item in items} == {"file:x"}


def test_a_replace_mapping_is_one_assignment_and_an_empty_mapping_is_too():
    items = assignments_from_mapping(load_yaml("a: !replace {b: 1, c: 2}\nd: {}\n"), "file:x")
    assert [(item.path, type(item.value).__name__) for item in items] == [
        (("a",), "Replace"),
        (("d",), "dict"),
    ]


def test_higher_levels_override_lower_ones_leaf_by_leaf():
    result = merged(
        file_level("a: {b: 1, c: 2}\nd: x\n", "low"),
        file_level("a: {c: 3, e: 4}\n", "high"),
    )
    assert result.data == {"a": {"b": 1, "c": 3, "e": 4}, "d": "x"}
    assert result.origins == {
        ("a", "b"): "file:low",
        ("a", "c"): "file:high",
        ("a", "e"): "file:high",
        ("d",): "file:low",
    }


def test_lists_are_leaves_replaced_whole():
    result = merged(file_level("a: [1, 2, 3]\n"), file_level("a: [9]\n", "high"))
    assert result.data == {"a": [9]}
    assert result.origins == {("a",): "file:high"}


def test_replace_replaces_the_subtree_instead_of_merging():
    low = file_level("io: {out: {kind: tensor, dtype: float32}}\n", "low")
    merge = file_level("io: {out: {kind: python}}\n", "merge")
    replace = file_level("io: {out: !replace {kind: python}}\n", "replace")
    assert merged(low, merge).data == {"io": {"out": {"kind": "python", "dtype": "float32"}}}
    result = merged(low, replace)
    assert result.data == {"io": {"out": {"kind": "python"}}}
    assert result.origins == {("io", "out"): "file:replace"}
    assert type(result.data["io"]["out"]) is dict  # plain data once merged


def test_null_is_a_plain_value_not_a_removal():
    result = merged(file_level("a: {b: 1}\n"), file_level("a: {b: null}\n", "high"))
    assert result.data == {"a": {"b": None}}


def test_an_empty_mapping_keeps_what_is_there_and_creates_what_is_not():
    assert merged(file_level("a: {b: 1}\n"), file_level("a: {}\nc: {}\n", "high")).data == {
        "a": {"b": 1},
        "c": {},
    }
    assert merged(file_level("a: {}\n")).data == {"a": {}}
    with pytest.raises(LevelError, match="can't be a mapping"):
        merged(file_level("a: 5\n"), file_level("a: {}\n", "high"))


def test_an_index_assigns_into_an_existing_element():
    low = file_level("io: {shape: [1, {min: 1, max: 4}]}\n", "low")
    high = Level(
        "flags",
        [
            Assignment(("io", "shape", 1, "max"), 8, "flag:--io.shape[1].max"),
            Assignment(("io", "shape", 0), 2, "flag:x"),
        ],
    )
    result = merged(low, high)
    assert result.data == {"io": {"shape": [2, {"min": 1, "max": 8}]}}
    assert result.origins[("io", "shape", 0)] == "flag:x"


@pytest.mark.parametrize(
    ("path", "message"),
    [
        (("a", 2), "index 2 is beyond the end of a (length 2)"),
        (("a", 5, "x"), "index 5 is beyond the end of a (length 2)"),
        (("a", 0, "x"), "a[0] is not a mapping"),
        (("b", 0), "b is not a list"),
        (("c", "d"), "c is not a mapping (set by low)"),
        (("missing", 0), "doesn't exist"),
    ],
)
def test_bad_paths_fail_naming_what_is_wrong(path, message):
    low = file_level("a: [1, 2]\nb: {x: 1}\nc: 5\n", "low")
    with pytest.raises(
        LevelError,
        match=message.replace("(", r"\(").replace(")", r"\)").replace("[", r"\[").replace("]", r"\]"),
    ):
        merged(low, Level("high", [Assignment(path, 1, "flag:x")]))


def test_paths_equal_or_overlapping_within_one_level_fail_naming_both():
    level = Level(
        "environment",
        [
            Assignment(("io", "shape"), [1], "env:SERVEMI__SPEC__IO__SHAPE"),
            Assignment(("io", "shape", 0), 2, "env:SERVEMI__SPEC__IO__SHAPE__0"),
            Assignment(("a",), 1, "env:A"),
            Assignment(("a",), 2, "env:A2"),
        ],
    )
    with pytest.raises(LevelError) as caught:
        merge_levels([level])
    assert caught.value.errors == [
        "environment: a (A) set twice a (A2)",
        "environment: io.shape (SERVEMI__SPEC__IO__SHAPE) overlaps io.shape[0] (SERVEMI__SPEC__IO__SHAPE__0)",
    ]


def test_siblings_within_one_level_do_not_overlap():
    level = Level(
        "x", [Assignment(("a", "b"), 1, "o"), Assignment(("a", "c"), 2, "o"), Assignment(("ab",), 3, "o")]
    )
    assert merge_levels([level]).data == {"a": {"b": 1, "c": 2}, "ab": 3}


def test_a_later_level_may_set_what_an_earlier_one_did():
    low = Level("low", [Assignment(("a", "b"), 1, "o1")])
    high = Level("high", [Assignment(("a",), 5, "o2")])  # a scalar over a mapping: the higher level wins
    result = merge_levels([low, high])
    assert result.data == {"a": 5} and result.origins == {("a",): "o2"}


def test_merging_does_not_alias_its_inputs():
    value = [1, [2]]
    result = merge_levels([Level("x", [Assignment(("a",), value, "o")])])
    result.data["a"][1].append(3)
    assert value == [1, [2]]


# --- environment variables ----------------------------------------------------------------


def test_env_vars_become_paths_with_indexes_and_parsed_values():
    environ = {
        "SERVEMI__SPEC__METADATA__VERSION": "1.2.0",
        "SERVEMI__SPEC__IO__SHAPE__0": "4",
        "SERVEMI__SPEC__ENVIRONMENT__DEVICES": "[cpu]",
        "SERVEMI__SPEC__ENVIRONMENT__INDEX": "null",
        "UNRELATED": "x",
        "SERVEMI_DEB_WHEELS": "/w",
    }
    items = assignments_from_env(environ, "SERVEMI")
    assert [(item.path, item.value) for item in items] == [
        (("spec", "environment", "devices"), ["cpu"]),
        (("spec", "environment", "index"), None),
        (("spec", "io", "shape", 0), 4),
        (("spec", "metadata", "version"), "1.2.0"),
    ]
    assert items[-1].origin == "env:SERVEMI__SPEC__METADATA__VERSION"


def test_env_value_of_a_string_field_is_raw_text():
    def mode(path):
        return {("metadata", "version"): "raw", ("environment", "index"): "nullable"}.get(path)

    environ = {
        "SERVEMI__METADATA__VERSION": "1.10",
        "SERVEMI__X": "1.10",
        "SERVEMI__ENVIRONMENT__INDEX": "https://a/b",
    }
    items = assignments_from_env(environ, "SERVEMI", string_mode=mode)
    assert [(item.path, item.value) for item in items] == [
        (("environment", "index"), "https://a/b"),
        (("metadata", "version"), "1.10"),
        (("x",), 1.1),
    ]
    assert (
        assignments_from_env({"SERVEMI__ENVIRONMENT__INDEX": "null"}, "SERVEMI", string_mode=mode)[0].value
        is None
    )


def test_env_vars_of_other_documents_can_be_skipped():
    environ = {"SERVEMI__SPEC__A": "1", "SERVEMI__PACKAGE__B": "2", "SERVEMI__LOG__LEVEL": "debug"}
    items = assignments_from_env(environ, "SERVEMI", skip_second=["spec", "package", "importer"])
    assert [item.path for item in items] == [("log", "level")]


def test_a_bad_env_name_or_value_fails_naming_the_variable():
    with pytest.raises(LevelError, match="SERVEMI____X"):
        assignments_from_env({"SERVEMI____X": "1"}, "SERVEMI")
    with pytest.raises(LevelError, match="SERVEMI__A: can't read '\\[1' as a YAML value"):
        assignments_from_env({"SERVEMI__A": "[1"}, "SERVEMI")
    with pytest.raises(LevelError, match="can't start with an index"):
        assignments_from_env({"SERVEMI__0__A": "1"}, "SERVEMI")


# --- flags ----------------------------------------------------------------------------------


def test_flags_are_kebab_case_paths_with_yaml_values():
    items = assignments_from_flags(
        [("--io.parameters.top-k.default", "3"), ("--metadata.version", "1.2.0"), ("--environment.devices", "[cpu]"),
         ("--io.inputs.image.shape[1].max", "64")]
    )  # fmt: skip
    assert [(item.path, item.value) for item in items] == [
        (("io", "parameters", "top_k", "default"), 3),
        (("metadata", "version"), "1.2.0"),
        (("environment", "devices"), ["cpu"]),
        (("io", "inputs", "image", "shape", 1, "max"), 64),
    ]
    assert items[0].origin == "flag:--io.parameters.top-k.default"


def test_a_snake_case_flag_is_refused_naming_the_kebab_case_one():
    with pytest.raises(LevelError) as caught:
        assignments_from_flags(
            [("--io.parameters.top_k.default", "3"), ("--model.inference_args.leaf_size.default", "1")]
        )
    assert caught.value.errors == [
        "unknown flag --io.parameters.top_k.default: use --io.parameters.top-k.default",
        "unknown flag --model.inference_args.leaf_size.default: use --model.inference-args.leaf-size.default",
    ]


def test_a_flag_that_is_not_a_path_is_refused():
    with pytest.raises(LevelError, match="not a field path"):
        assignments_from_flags([("--a..b", "1")])


def test_flag_values_of_string_fields_are_raw():
    items = assignments_from_flags(
        [("--metadata.version", "1.10")],
        string_mode=lambda path: "raw" if path == ("metadata", "version") else None,
    )
    assert items[0].value == "1.10"


def test_a_replace_value_survives_the_merge_as_plain_data():
    level = Level("x", [Assignment(("a",), Replace({"b": 1}), "o")])
    assert merge_levels([level]).data == {"a": {"b": 1}}


def test_a_mapping_value_on_a_variable_or_flag_means_its_leaves():
    items = assignments_from_flags([("--io.inputs.image.shape[1]", "{max: 64}")])
    assert [(item.path, item.value) for item in items] == [(("io", "inputs", "image", "shape", 1, "max"), 64)]
    low = Level(
        "low",
        assignments_from_mapping(
            {"io": {"inputs": {"image": {"shape": [3, {"name": "h", "min": 1, "max": 8}]}}}}, "x"
        ),
    )
    assert merge_levels([low, Level("flags", items)]).data["io"]["inputs"]["image"]["shape"][1] == {
        "name": "h",
        "min": 1,
        "max": 64,
    }
    env = assignments_from_env({"SERVEMI__A": "{b: 1, c: {d: 2}}"}, "SERVEMI")
    assert [(item.path, item.value) for item in env] == [(("a", "b"), 1), (("a", "c", "d"), 2)]


def test_replace_is_only_for_files():
    with pytest.raises(LevelError, match="!replace can only be used in a file"):
        assignments_from_env({"SERVEMI__A": "!replace {kind: python}"}, "SERVEMI")
    with pytest.raises(LevelError, match="!replace can only be used in a file"):
        assignments_from_flags([("--a", "!replace {kind: python}")])
