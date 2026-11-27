"""The Python packager's lock request and its wheel (MVP-V-008, MVP-D-019)."""

from __future__ import annotations

import hashlib
import zipfile

import pytest

from servemi_package_python import PACKAGER
from servemi_package_python.generate import all_dependencies


def test_the_lock_request_has_every_dependency_and_the_lowest_admitted_python(workspaces, generate):
    spec, config, _ = generate(workspaces("knn-model"))
    (request,) = PACKAGER().lock_requests(spec, config)
    assert request.filename == "pylock.toml"
    assert list(request.dependencies) == all_dependencies(spec)
    assert request.platform == "x86_64-manylinux_2_28"
    assert request.python.startswith("3.12")


def test_the_test_command_waits_for_feature_7(workspaces, generate, tmp_path):
    from servemi.errors import ServemiError

    with pytest.raises(ServemiError, match="feature 7"):
        PACKAGER().test(tmp_path, tmp_path)


@pytest.fixture
def built(workspaces, generate, tmp_path):
    """A wheel built twice from the same source: (first wheel, second wheel)."""
    _, _, out = generate(workspaces("minimal"))
    wheels = []
    for name in ("dist-one", "dist-two"):
        try:
            wheels.extend(PACKAGER().assemble(out, tmp_path / name))
        except Exception as error:  # building needs hatchling from an index
            pytest.skip(f"cannot build a wheel here: {error}")
    return wheels


def test_the_wheel_holds_the_package_and_is_reproducible(built):
    first, second = built
    assert first.name.endswith(".whl")
    assert hashlib.sha256(first.read_bytes()).hexdigest() == hashlib.sha256(second.read_bytes()).hexdigest()
    names = zipfile.ZipFile(first).namelist()
    assert any(n.endswith("/_schema.py") for n in names)
    assert any(n.endswith("/_servemi/spec.yaml") for n in names)
    assert not (first.parent / ".gitignore").exists()
