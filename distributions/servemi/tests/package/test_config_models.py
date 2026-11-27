"""The package config models extend one another (R-FUNC-PKG-004)."""

from __future__ import annotations

from servemi.package_config import PACKAGE_CONFIG_MODELS, DebConfig, PythonConfig, RestConfig


def test_each_packager_config_accepts_every_field_of_the_one_below():
    assert issubclass(DebConfig, PythonConfig) and issubclass(RestConfig, DebConfig)
    python = set(PythonConfig.model_fields)
    deb = set(DebConfig.model_fields)
    rest = set(RestConfig.model_fields)
    assert python <= deb <= rest
    assert deb - python and rest - deb


def test_the_models_are_registered_by_packager_name():
    assert PACKAGE_CONFIG_MODELS == {"python": PythonConfig, "deb": DebConfig, "rest": RestConfig}
