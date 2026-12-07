"""R-REUSE-001: with only servemi-spec installed a spec can be loaded, validated, serialised and
integrity-checked, and importing servemi_spec pulls in no other ServeMI distribution."""

import json
import subprocess
import sys
from importlib import metadata
from pathlib import Path

CORPUS = Path(__file__).parent / "corpus" / "valid"


def test_importing_servemi_spec_imports_no_other_servemi_distribution():
    code = (
        "import sys, json; import servemi_spec; "
        "print(json.dumps(sorted(m for m in sys.modules if m.split('.')[0].startswith('servemi') "
        "and m.split('.')[0] != 'servemi_spec')))"
    )
    out = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == []


def test_the_declared_dependencies_name_no_other_servemi_distribution():
    requirements = metadata.requires("servemi-spec") or []
    assert not [r for r in requirements if r.lower().startswith("servemi")], requirements


def test_a_spec_can_be_used_end_to_end_with_the_public_api(tmp_path):
    code = f"""
import servemi_spec as s
spec = s.load_spec_file({str(CORPUS / "knn-model.yaml")!r})
assert s.load_spec_json(s.dump_spec_json(spec)).name == spec.name
data = s.spec_data(spec)
data["integrity"] = s.make_integrity(data, __import__("pathlib").Path({str(tmp_path)!r}))
assert s.check_integrity(data, __import__("pathlib").Path({str(tmp_path)!r})) == []
assert set(s.export_json_schema(spec, form="batch")) == {{"request", "response"}}
print("ok")
"""
    out = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "ok"
