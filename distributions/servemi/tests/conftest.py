from __future__ import annotations

import copy
from pathlib import Path

import pytest

from servemi_spec._runtime.yamlconf import load_yaml_file, to_plain

SPEC_CORPUS = Path(__file__).parents[2] / "servemi-spec" / "tests" / "corpus" / "valid"


@pytest.fixture
def clean_env(monkeypatch, tmp_path):
    """No SERVEMI__ variables, and XDG directories inside the test's tmp_path."""
    import os

    for name in list(os.environ):
        if name.startswith("SERVEMI__") or name.startswith("XDG_"):
            monkeypatch.delenv(name)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    return home


@pytest.fixture
def knn_data():
    return copy.deepcopy(to_plain(load_yaml_file(SPEC_CORPUS / "knn-model.yaml")))
