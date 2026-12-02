"""The package config schemas: R-FUNC-CFG-002 (prefixes), R-FUNC-CFG-005, R-FUNC-PKG-004 (subclasses),
R-INT-004 (a package config)."""

import copy

import pytest
from pydantic import ValidationError

from servemi.package_config import DebConfig, PythonConfig, RestConfig, derive_env_prefix
from servemi_spec import Spec, default_target_python, python_versions_admitted, validate_spec_data
from servemi_spec.errors import format_errors

PYTHON = {
    "packager": "python",
    "package": {"name": "knn-model", "version": "1.0.0", "env_prefix": "KNN_MODEL"},
    "target": {"python": "3.12"},
    "archive": "file:///home/ada/.local/share/servemi/archive/",
}
DEB = {
    **PYTHON,
    "packager": "deb",
    "deb": {
        "release": "noble",
        "arch": "amd64",
        "install_root": "/opt/servemi-model-knn-model",
        "maintainer": "Ada Example <ada@example.org>",
        "package_source": {"index": "https://example.org/simple/"},
    },
}
REST = {**DEB, "packager": "rest", "rest": {"name": "knn-model-rest", "env_prefix": "KNN_MODEL_REST"}}


@pytest.fixture
def spec(knn_data) -> Spec:
    knn_data["environment"]["python"] = ">=3.11,<3.14"
    return validate_spec_data(knn_data)


def errors(model, data, spec):
    with pytest.raises(ValidationError) as caught:
        model.model_validate(data, context={"spec": spec})
    return format_errors(caught.value)


@pytest.mark.parametrize(("model", "data"), [(PythonConfig, PYTHON), (DebConfig, DEB), (RestConfig, REST)])
def test_the_design_examples_are_valid(model, data, spec):
    model.model_validate(data, context={"spec": spec})


def test_target_python_is_chosen_from_the_spec_range(spec):
    assert python_versions_admitted(spec) == ["3.11", "3.12", "3.13"]
    assert default_target_python(spec) == "3.13"
    data = copy.deepcopy(PYTHON)
    data["target"]["python"] = "3.14"
    assert errors(PythonConfig, data, spec) == [
        "target.python: Python 3.14 is outside the spec's environment.python '>=3.11,<3.14' (expected one of 3.11, 3.12, 3.13)"
    ]
    for value in ("3.10", "3.16", "3.12.4"):
        data["target"]["python"] = value
        assert errors(PythonConfig, data, spec) == [
            f"target.python: '{value}' is not a supported Python minor version; "
            "the spec's environment.python '>=3.11,<3.14' admits 3.11, 3.12, 3.13"
        ]


def test_target_python_needs_the_spec():
    with pytest.raises(ValidationError, match="can only be checked against its spec"):
        PythonConfig.model_validate(PYTHON)


@pytest.mark.parametrize(
    ("name", "prefix"),
    [("knn-model-v2", "KNN_MODEL_V2"), ("knn-model", "KNN_MODEL"), ("a1-b2-c3", "A1_B2_C3"), ("x", "X")],
)
def test_prefix_derivation(name, prefix):
    assert derive_env_prefix(name) == prefix


@pytest.mark.parametrize(
    "prefix", ["KNN__MODEL", "knn_model", "Knn_Model", "_KNN", "KNN_", "1KNN", "", "SERVEMI"]
)
def test_a_bad_env_prefix_is_rejected(prefix, spec):
    data = copy.deepcopy(PYTHON)
    data["package"]["env_prefix"] = prefix
    assert errors(PythonConfig, data, spec)[0].startswith("package.env_prefix: ")


@pytest.mark.parametrize(
    ("change", "line"),
    [
        (lambda d: d["package"].__setitem__("version", 1), "package.version: wrong type: got an integer (expected a string)"),
        (lambda d: d["deb"].__delitem__("maintainer"), "deb.maintainer: field required"),
        (lambda d: d["deb"].__setitem__("extra", 1), "deb.extra: unknown field"),
        (lambda d: d["deb"].__setitem__("release", "jammy"), "deb.release: invalid value 'jammy' (expected 'noble')"),
    ],
)  # fmt: skip
def test_package_config_errors_name_the_path(change, line, spec):
    data = copy.deepcopy(DEB)
    change(data)
    assert line in errors(DebConfig, data, spec)


@pytest.mark.parametrize("source", [{}, {"index": "https://x/simple/", "wheels": "file:///w/"}])
def test_the_package_source_has_exactly_one_key(source, spec):
    data = copy.deepcopy(DEB)
    data["deb"]["package_source"] = source
    assert errors(DebConfig, data, spec) == ["deb.package_source: needs exactly one of 'index' and 'wheels'"]


@pytest.mark.parametrize("root", ["opt/x", "/opt/../x", "/", "/opt//x"])
def test_the_install_root_is_an_absolute_normal_path(root, spec):
    data = copy.deepcopy(DEB)
    data["deb"]["install_root"] = root
    assert errors(DebConfig, data, spec)[0].startswith("deb.install_root: ")


def test_each_config_extends_the_one_below():
    """Every field of the extended config is a field of the extending one (R-FUNC-PKG-004)."""
    assert issubclass(RestConfig, DebConfig) and issubclass(DebConfig, PythonConfig)
    assert set(PythonConfig.model_fields) <= set(DebConfig.model_fields) <= set(RestConfig.model_fields)


def _paths(model, prefix=()):
    from pydantic import BaseModel

    for name, info in model.model_fields.items():
        path = (*prefix, info.alias or name)
        annotation = info.annotation
        members = getattr(annotation, "__args__", (annotation,))
        nested = [m for m in members if isinstance(m, type) and issubclass(m, BaseModel)]
        if nested:
            for member in nested:
                yield from _paths(member, path)
        yield path


def test_no_package_config_path_is_a_spec_path():
    """R-FUNC-CFG-005: apart from each document's own integrity block, over the three configs."""
    spec_paths = set(_paths(Spec))
    for model in (PythonConfig, DebConfig, RestConfig):
        shared = {path for path in _paths(model) if path in spec_paths}
        assert shared == {("integrity",)}, shared


@pytest.mark.parametrize(
    ("source", "ok"),
    [({"index": "https://example.org/simple/"}, True), ({"index": "file:///srv/simple/"}, True),
     ({"wheels": "file:///srv/wheels/"}, True), ({"index": "example.org/simple"}, False),
     ({"wheels": "/srv/wheels"}, False), ({"wheels": "https://example.org/wheels/"}, False)],
)  # fmt: skip
def test_the_package_source_is_a_url(source, ok, spec):
    data = copy.deepcopy(DEB)
    data["deb"]["package_source"] = source
    if ok:
        DebConfig.model_validate(data, context={"spec": spec})
    else:
        assert errors(DebConfig, data, spec)[0].startswith("deb.package_source.")


def test_a_patch_floor_still_admits_its_minor(knn_data):
    from packaging.specifiers import SpecifierSet

    from servemi_spec.models import lowest_patch_admitted

    knn_data["environment"]["python"] = ">=3.12.4,<3.12.6"
    spec = validate_spec_data(knn_data)
    assert python_versions_admitted(spec) == ["3.12"]
    assert lowest_patch_admitted(SpecifierSet(">=3.12.4,<3.12.6"), "3.12") == "3.12.4"


def test_the_default_rest_name_fits_for_the_longest_package_name(spec):
    data = copy.deepcopy(REST)
    data["package"]["name"] = "a" * 81
    data["rest"]["name"] = "a" * 81 + "-rest"
    RestConfig.model_validate(data, context={"spec": spec})
