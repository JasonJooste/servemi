from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest

from servemi_spec._runtime.yamlconf import load_yaml_file, to_plain

CORPUS = Path(__file__).parent / "corpus"
VALID = sorted((CORPUS / "valid").glob("*.yaml"))


@pytest.fixture(params=VALID, ids=lambda path: path.stem)
def valid_path(request: pytest.FixtureRequest) -> Path:
    return request.param


def load_data(name: str) -> dict[str, Any]:
    """A fresh copy of a corpus spec's data."""
    return copy.deepcopy(to_plain(load_yaml_file(CORPUS / "valid" / f"{name}.yaml")))


@pytest.fixture
def corpus_data():
    """``corpus_data("knn-model")``: a fresh copy of that corpus spec's data."""
    return load_data


@pytest.fixture
def knn() -> dict[str, Any]:
    return load_data("knn-model")
