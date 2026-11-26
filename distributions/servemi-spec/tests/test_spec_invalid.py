"""R-FUNC-SPEC-002 and the field-level rules of R-FUNC-SPEC-003 to -020: a corpus of invalid specs.

Every case changes a valid corpus spec and must fail naming the field (and saying why); the valid
corpus must pass.
"""

import copy
import re
from pathlib import Path

import pytest

from servemi_spec import SpecError, validate_spec_data
from servemi_spec._runtime.yamlconf import load_yaml_file, to_plain

CASES = to_plain(load_yaml_file(Path(__file__).parent / "corpus" / "invalid.yaml"))


def _parse_path(path: str) -> list[str | int]:
    """``examples[0].request.inputs.a`` -> parts; a ``$defs`` or dotted key is taken whole."""
    parts: list[str | int] = []
    for token in re.findall(r"[^.\[\]]+|\[\d+\]", path):
        parts.append(int(token[1:-1]) if token.startswith("[") else token)
    return parts


def _walk(data, parts):
    for part in parts[:-1]:
        data = data[part]
    return data


def apply_case(case, base):
    data = copy.deepcopy(base)
    for path in case.get("delete", []):
        parts = _parse_path(path)
        del _walk(data, parts)[parts[-1]]
    for path, value in case.get("set", {}).items():
        parts = _parse_path(path)
        target = _walk(data, parts)
        if isinstance(target, dict) or parts[-1] < len(target):
            target[parts[-1]] = value
        else:
            target.append(value)
    return data


def test_the_corpus_has_at_least_forty_invalid_specs():
    assert len(CASES) >= 40
    assert len({case["id"] for case in CASES}) == len(CASES)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_invalid_spec_is_rejected_naming_the_field(case, corpus_data):
    data = apply_case(case, corpus_data(case["base"]))
    with pytest.raises(SpecError) as caught:
        validate_spec_data(data)
    lines = caught.value.errors
    wanted = case["path"]
    matching = [line for line in lines if line.startswith(f"{wanted}: ")]
    assert matching, f"no error at {wanted!r}; got:\n" + "\n".join(lines)
    assert any(case["message"] in line for line in matching), f"{case['message']!r} not in:\n" + "\n".join(
        matching
    )
