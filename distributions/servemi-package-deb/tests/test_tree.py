"""The deb's package tree and build (MVP-V-014)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from servemi.package_config import PACKAGE_CONFIG_MODELS
from servemi_package_deb import PACKAGER
from servemi_package_deb.testing import check_deb
from servemi_package_deb.tree import UV_SHA256, UV_VERSION, build_deb, deb_version, write_tree
from servemi_spec import validate_spec_data
from servemi_spec.yamlconf import load_yaml_file, to_plain


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ("1.0.0", "1.0.0"),
        ("1.0.0rc1", "1.0.0~rc1"),
        ("2.1a3", "2.1~a3"),
        ("1.0.dev2", "1.0~dev2"),
        ("1.0.post1", "1.0+post1"),
    ],
)
def test_pre_releases_sort_before_the_release(version, expected):
    assert deb_version(version) == expected


CORPUS = Path(__file__).parents[2] / "servemi-spec" / "tests" / "corpus" / "valid" / "minimal.yaml"


def config(root: str = "/opt/servemi-model-m-model", **source):
    data = {
        "packager": "deb",
        "package": {"name": "m-model", "version": "1.0.0rc1", "env_prefix": "M_MODEL"},
        "target": {"python": "3.12"},
        "archive": "file:///archive/",
        "deb": {
            "release": "noble",
            "arch": "amd64",
            "install_root": root,
            "maintainer": "Ada <ada@example.org>",
            "package_source": source or {"wheels": "file:///srv/wheels"},
        },
    }
    return PACKAGE_CONFIG_MODELS["deb"].model_validate(
        data, context={"spec": validate_spec_data(to_plain(load_yaml_file(CORPUS)))}
    )


@pytest.fixture
def tree(tmp_path):
    lock = tmp_path / "pylock.toml"
    lock.write_text('lock-version = "1.0"\n')
    readme = tmp_path / "README.md"
    readme.write_text("# m-model\n")

    def make(cfg=None, **kwargs):
        target = tmp_path / "tree"
        write_tree(
            target,
            config=cfg or config(),
            lock=lock,
            readme=readme,
            description="Classifies things.\n\nIt is small.",
            license="MIT",
            authors=["Ada", "Grace"],
            source="https://example.org/m",
            python="3.12",
            **kwargs,
        )
        return target

    return make


def test_the_tree_holds_the_lock_the_scripts_and_the_documents(tree):
    root = tree()
    assert (root / "opt/servemi-model-m-model/share/pylock.toml").read_text() == 'lock-version = "1.0"\n'
    env = (root / "opt/servemi-model-m-model/share/install.env").read_text()
    assert f"UV_VERSION={UV_VERSION}" in env and f"UV_SHA256={UV_SHA256}" in env
    assert "PYTHON=3.12" in env and "SOURCE_WHEELS=/srv/wheels" in env and "SOURCE_INDEX=\n" in env
    for script in ("postinst", "prerm", "postrm"):
        path = root / "DEBIAN" / script
        assert path.read_text().startswith("#!/bin/sh\n") and path.stat().st_mode & 0o111
    assert (root / "usr/share/doc/servemi-model-m-model/README.md").read_text() == "# m-model\n"


def test_the_control_file_states_the_interfaces(tree):
    control = (tree() / "DEBIAN" / "control").read_text()
    assert "Package: servemi-model-m-model\nVersion: 1.0.0~rc1\nArchitecture: amd64\n" in control
    assert "Maintainer: Ada <ada@example.org>\n" in control and "Depends: ca-certificates, curl\n" in control
    assert "Description: Classifies things.\n .\n It is small.\n .\n Supported interfaces:" in control
    assert "not for installing packages into" in control


def test_the_copyright_file_carries_the_model_licence_alone(tree):
    text = (tree() / "usr/share/doc/servemi-model-m-model/copyright").read_text()
    assert "License: MIT\n" in text and "Copyright: Ada, Grace\n" in text
    assert "MIT-0" not in text and "SPDX" not in text


def test_a_configured_install_root_replaces_the_default_everywhere(tree):
    root = tree(config("/srv/models/m"))
    assert (root / "srv/models/m/share/install.env").is_file() and not (root / "opt").exists()
    assert "ROOT=/srv/models/m\n" in (root / "DEBIAN/postinst").read_text()
    assert 'rm -rf "/srv/models/m"' in (root / "DEBIAN/postrm").read_text()
    assert "/srv/models/m/python" in (root / "DEBIAN/control").read_text()


def test_a_package_index_source_is_written_for_postinst(tree):
    root = tree(config(index="https://packages.example.org/simple/"))
    env = (root / "opt/servemi-model-m-model/share/install.env").read_text()
    assert "SOURCE_INDEX=https://packages.example.org/simple/\n" in env and "SOURCE_WHEELS=\n" in env


def test_postinst_is_safe_to_run_again_and_checks_what_it_downloads(tree):
    script = (tree() / "DEBIAN/postinst").read_text()
    assert "sha256sum -c" in script and "SERVEMI_DEB_WHEELS" in script
    assert 'rm -rf "$ROOT/python"' in script and "EXTERNALLY-MANAGED" in script
    assert '[ ! -e "/etc/$PACKAGE/config.yaml" ]' in script
    for name in ("postinst", "prerm", "postrm"):
        done = subprocess.run(["sh", "-n", str(tree() / "DEBIAN" / name)], capture_output=True, text=True)
        assert done.returncode == 0, done.stderr


def test_the_deb_is_reproducible(tree, tmp_path):
    root = tree()
    first = build_deb(root, tmp_path / "one")
    second = build_deb(root, tmp_path / "two")
    assert first.name == "servemi-model-m-model_1.0.0~rc1_amd64.deb"
    assert first.read_bytes() == second.read_bytes()


def test_the_packager_extends_the_python_packager():
    from servemi_package_python import PythonPackager

    assert issubclass(PACKAGER, PythonPackager) and PACKAGER.name == "deb"
    assert PACKAGER.config_model is PACKAGE_CONFIG_MODELS["deb"]


def test_a_deb_with_no_container_runtime_is_not_tested(tmp_path, monkeypatch):
    monkeypatch.setattr("servemi_package_deb.testing.container_runtime", lambda: None)
    outcome = check_deb(tmp_path / "x.deb", tmp_path)
    assert outcome.status == "not-tested" and outcome.reason == "no container runtime"


def test_a_wheel_is_tested_by_the_python_packager(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr(
        "servemi_package_python.testing.check_wheel",
        lambda wheel, run, artifact_cache=None: seen.setdefault("wheel", wheel) and None,
    )
    PACKAGER().test(Path(tmp_path / "x-1-py3-none-any.whl"), tmp_path)
    assert seen["wheel"].name == "x-1-py3-none-any.whl"
