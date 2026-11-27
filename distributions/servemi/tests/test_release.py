"""The repository's release checks (R-CM-001, R-CM-003, R-INST-001, R-FUNC-CFG-001)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


def script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_distributions_share_one_version_and_pin_each_other():
    assert script("check_versions").problems() == []


def test_a_tag_must_match_the_version_and_the_changelog():
    check = script("check_versions")
    assert check.problems(tag="v0.1.0") == []
    assert any("does not match" in p for p in check.problems(tag="v9.9.9"))
    assert any("no entry" in p for p in check.problems(tag="v9.9.9"))


def test_a_distribution_that_drifts_is_reported(tmp_path):
    check = script("check_versions")
    for name, version, dependency in (("a", "1.0.0", ""), ("b", "1.0.1", '"a==0.9.0"')):
        directory = tmp_path / "distributions" / name
        directory.mkdir(parents=True)
        (directory / "pyproject.toml").write_text(
            f'[project]\nname = "{name}"\nversion = "{version}"\ndependencies = [{dependency}]\n'
        )
    found = check.problems(root=tmp_path)
    assert any("do not share one version" in p for p in found)
    assert any("b depends on 'a==0.9.0', expected a==1.0.0" in p for p in found)


@pytest.mark.parametrize("page", ["docs/guide/reference/settings.md"])
def test_a_generated_page_is_current(page):
    gen = script("gen_docs")
    assert (ROOT / page).read_text(encoding="utf-8") == getattr(gen, gen.PAGES[page])()
