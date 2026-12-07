"""The wire adapters' JSON Schemas equal the spec's export (R-FUNC-SPEC-016, R-FUNC-SPEC-017).

The generated package can't import ``servemi_spec`` (R-FUNC-PKG-002), so each adapter builds its own
schema; these tests are what keeps the two implementations equal.
"""

from __future__ import annotations

import pytest

from servemi_spec import export_json_schema, load_spec_file


def strip(schema):
    """Titles and descriptions of pydantic's own are not part of the comparison."""
    if isinstance(schema, dict):
        return {k: strip(v) for k, v in schema.items() if k != "title"}
    if isinstance(schema, list):
        return [strip(v) for v in schema]
    return schema


@pytest.mark.parametrize("which", ["tensor", "tensor_batched", "table", "table_batched"])
def test_input_and_output_field_schemas_equal_the_export(which, request):
    built = request.getfixturevalue(which)
    spec = load_spec_file(built.package_dir / "_servemi" / "spec.yaml")
    module = built.load()
    for form, inputs, outputs in (
        ("single", module.Inputs, module.Outputs),
        ("batch", module.InputsBatch, module.OutputsBatch),
    ):
        exported = export_json_schema(spec, form=form)
        for cls, key in ((inputs, "inputs"), (outputs, "outputs")):
            ours = cls.model_json_schema()
            theirs = exported["request" if key == "inputs" else "response"]["properties"][key]
            assert strip(ours["properties"]) == strip(theirs["properties"]), (which, form, key)
