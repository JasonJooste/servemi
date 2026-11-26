"""Documents from levels: R-FUNC-IMP-010 to -012, R-FUNC-CFG-003, R-INT-004 (a spec)."""

import pytest

from servemi.config.builders import build_spec, merge
from servemi.config.documents import (
    check_assignments,
    env_level,
    flag_level,
    load_config_files,
    package_document,
    settings_document,
    spec_document,
)
from servemi.errors import ServemiError
from servemi_spec import spec_data
from servemi_spec._runtime.yamlconf import Level, assignments_from_mapping, dump_yaml

DOCS = {"spec": spec_document(), "servemi": settings_document()}


def write(tmp_path, name, data):
    path = tmp_path / name
    path.write_text(dump_yaml(data) if not isinstance(data, str) else data)
    return path


def test_env_sets_a_spec_field_as_text(knn_data):
    level = env_level(
        spec_document(), {"SERVEMI__SPEC__METADATA__VERSION": "1.10", "SERVEMI__LOG__LEVEL": "x"}
    )
    assert [(a.path, a.value, a.origin) for a in level.assignments] == [
        (("metadata", "version"), "1.10", "env:SERVEMI__SPEC__METADATA__VERSION")
    ]


def test_env_parses_typed_and_nullable_spec_fields():
    environ = {
        "SERVEMI__SPEC__IO__BATCHED": "true",
        "SERVEMI__SPEC__ENVIRONMENT__INDEX": "null",
        "SERVEMI__SPEC__ENVIRONMENT__DEVICES": "[cpu]",
        "SERVEMI__SPEC__METADATA__CITATION": "Ada (2026)",
    }
    values = {a.path: a.value for a in env_level(spec_document(), environ).assignments}
    assert values == {
        ("io", "batched"): True,
        ("environment", "index"): None,
        ("environment", "devices"): ["cpu"],
        ("metadata", "citation"): "Ada (2026)",
    }


def test_only_the_merged_spec_is_validated(tmp_path, knn_data):
    """Two files that are each incomplete merge into a valid spec (R-FUNC-IMP-011)."""
    first = {key: knn_data[key] for key in ("servemi_spec", "metadata", "environment", "artifacts")}
    second = {key: knn_data[key] for key in ("model", "$defs", "io", "examples")}
    files = [write(tmp_path, "a.yaml", first), write(tmp_path, "b.yaml", second)]
    levels = load_config_files(files, DOCS)["spec"]
    environ = {"SERVEMI__SPEC__METADATA__VERSION": "1.2.0"}
    spec = build_spec(merge([*levels, env_level(spec_document(), environ)]).data)
    assert spec.metadata.version == "1.2.0"  # here the environment is the higher level
    knn_data["metadata"]["version"] = "1.2.0"
    assert spec_data(spec) == knn_data


def test_import_precedence_order(knn_data):
    """field defaults → user defaults → extracted → env → --config → flags, each overriding the last."""
    names = ["field defaults", "user defaults", "extracted", "environment", "file c.yaml", "flags"]
    levels = []
    for index, name in enumerate(names):
        levels.append(Level(name, assignments_from_mapping({"metadata": {"version": f"1.0.{index}"}}, name)))
        merged = merge([Level("base", assignments_from_mapping(knn_data, "base")), *levels])
        assert merged.data["metadata"]["version"] == f"1.0.{index}"
        assert merged.origins[("metadata", "version")] == name


def test_a_spec_error_lists_every_field_at_once(knn_data):
    knn_data["metadata"]["name"] = "Bad"
    del knn_data["io"]["batched"]
    with pytest.raises(ServemiError) as caught:
        build_spec(knn_data)
    assert [line.split(":")[0] for line in caught.value.messages] == ["metadata.name", "io.batched"]


def test_unknown_paths_name_their_origin(tmp_path):
    level = flag_level(spec_document(), [("--metadata.vrsion", "1"), ("--io.inputs.x.dtype", "float32")])
    assert [message for _, message in check_assignments(spec_document(), level.assignments)] == [
        "unknown flag --metadata.vrsion (no field `metadata.vrsion`)"
    ]
    path = write(tmp_path, "c.yaml", "metadata:\n  nme: x\n")
    level = load_config_files([path], DOCS)["spec"][0]
    assert check_assignments(spec_document(), level.assignments)[0][1] == f"{path}: no field `metadata.nme`"


def test_integrity_can_not_be_set_by_any_level(tmp_path):
    level = env_level(spec_document(), {"SERVEMI__SPEC__INTEGRITY__SPEC": "abc"})
    assert "computed by ServeMI" in check_assignments(spec_document(), level.assignments)[0][1]


@pytest.mark.parametrize(
    ("document", "data", "scope_text"),
    [
        ("spec", {"device": "cpu"}, "a runtime setting of a generated package"),
        ("spec", {"environment": {"device": "cpu"}}, "a runtime setting"),
        ("spec", {"target": {"python": "3.12"}}, "a package config field"),
        ("spec", {"deb": {"install_root": "/opt/x"}}, "a package config field"),
        ("spec", {"specs_dir": "x"}, "a ServeMI setting"),
        ("package", {"io": {"batched": True}}, "a spec field"),
        ("package", {"metadata": {"version": "1"}}, "a spec field"),
        ("package", {"device": "cpu"}, "a runtime setting"),
        ("package", {"deb": {"device": "cpu"}}, "a runtime setting"),
        ("package", {"packages_dir": "x"}, "a ServeMI setting"),
        ("servemi", {"metadata": {"name": "x"}}, "a spec field"),
        ("servemi", {"install_root": "/opt/x"}, "a package config field"),
        ("servemi", {"artifacts_dir": "/x"}, "a runtime setting"),
    ],
)
def test_a_field_of_another_scope_fails_naming_that_scope(document, data, scope_text):
    doc = {"spec": spec_document, "package": package_document, "servemi": settings_document}[document]()
    bad = check_assignments(doc, assignments_from_mapping(data, "file:x.yaml"))
    assert len(bad) == 1 and scope_text in bad[0][1], bad


def test_a_config_file_key_of_another_scope_fails_naming_it(tmp_path):
    path = write(tmp_path, "c.yaml", "device: cpu\nmetadata: {name: x}\nlog: {level: debug}\n")
    with pytest.raises(ServemiError) as caught:
        load_config_files([path], DOCS)
    assert caught.value.messages == [
        f"{path}: device: unknown field: it is a runtime setting of a generated package, set it in the package's config.yaml, with <PREFIX>__<SETTING> or a flag of the package's CLI"
    ]


def test_config_files_split_between_documents(tmp_path):
    path = write(tmp_path, "c.yaml", "metadata: {name: x}\nlog: {level: debug}\n")
    levels = load_config_files([path], DOCS)
    assert [a.path for a in levels["spec"][0].assignments] == [("metadata", "name")]
    assert [a.path for a in levels["servemi"][0].assignments] == [("log", "level")]


def test_bad_config_files(tmp_path):
    with pytest.raises(ServemiError, match="no such file"):
        load_config_files([tmp_path / "missing.yaml"], DOCS)
    with pytest.raises(ServemiError, match="duplicate key"):
        load_config_files([write(tmp_path, "d.yaml", "a: 1\na: 2\n")], DOCS)
    with pytest.raises(ServemiError, match="a mapping of fields"):
        load_config_files([write(tmp_path, "l.yaml", "[1, 2]\n")], DOCS)


def test_package_config_paths_are_checked_against_every_packager():
    level = env_level(
        package_document(), {"SERVEMI__PACKAGE__DEB__RELEASE": "noble", "SERVEMI__PACKAGE__REST__PORT": "1"}
    )
    bad = check_assignments(package_document(), level.assignments)
    assert [message for _, message in bad] == [
        "unknown environment variable SERVEMI__PACKAGE__REST__PORT (no field `rest.port`; it is a runtime setting of a generated package, set it in the package's config.yaml, with <PREFIX>__<SETTING> or a flag of the package's CLI)"
    ]


def test_package_env_values_and_precedence():
    """SERVEMI__PACKAGE__DEB__RELEASE=noble sets deb.release (R-FUNC-CFG-006's env level)."""
    level = env_level(
        package_document(),
        {"SERVEMI__PACKAGE__DEB__RELEASE": "noble", "SERVEMI__PACKAGE__TARGET__PYTHON": "3.12"},
    )
    assert {a.path: a.value for a in level.assignments} == {
        ("deb", "release"): "noble",
        ("target", "python"): "3.12",
    }


def test_importer_env_vars_take_string_values_as_text():
    from servemi.config.documents import importer_document

    level = env_level(
        importer_document(), {"SERVEMI__IMPORTER__ENTRY": "a: b", "SERVEMI__IMPORTER__EXTRACT_IO": "false"}
    )
    assert {a.path: a.value for a in level.assignments} == {
        ("importer", "entry"): "a: b",
        ("importer", "extract_io"): False,
    }
    assert check_assignments(importer_document(), level.assignments) == []
