"""The pure-Python importer's signatures: R-FUNC-IMP-004 and R-FUNC-IMP-019."""

from __future__ import annotations

import textwrap

import pytest

from servemi_spec.yamlconf import load_yaml_file, to_plain

BASE = """
metadata:
  name: shape-model
  version: 1.0.0
  description: A model.
  authors: [{name: Ada}]
  license: MIT
  source: https://example.org/m
environment:
  python: ">=3.11"
  dependencies: []
artifacts: {}
"""


def write_config(work, extra="", name="config.yaml"):
    path = work / name
    path.write_text(BASE + textwrap.dedent(extra))
    return path


@pytest.fixture
def do_import(run, latest, write_files, write_npy):
    def do_import(work, files, extra="", *args, capsys, example=True):
        """Import a model made of ``files``; returns (exit code, stderr, spec or None)."""
        model = write_files(work / "model", files)
        if example:
            write_npy(model / "examples" / "x.npy", "float32", (3,))
        config = write_config(work, extra)
        code, _, err = run(["import", "python", model, "--config", config, *args], capsys)
        spec = None
        if code == 0:
            spec = to_plain(load_yaml_file(latest(work, "shape-model") / "spec.yaml"))
        return code, err, spec

    return do_import


EXAMPLES = """
examples:
  - request: {inputs: {x: {file: examples/x.npy}}, parameters: {}}
    response: {outputs: {y: {file: examples/x.npy}}}
"""

TENSOR_X = 'x: NDArray[Shape["3"], Float32]'
IMPORTS = """
from numpydantic import NDArray, Shape
from numpydantic.dtype import Float32
from pydantic import BaseModel, Field
"""


def test_an_inputs_field_with_a_default_is_rejected(work, capsys, do_import):
    code, err, spec = do_import(
        work,
        {
            "m.py": IMPORTS
            + f"""
class Inputs(BaseModel):
    {TENSOR_X}
    note: str = ""

class Outputs(BaseModel):
    y: NDArray[Shape["3"], Float32]

class M:
    def predict(self, inputs: Inputs) -> Outputs: ...
"""
        },
        EXAMPLES,
        capsys=capsys,
    )
    assert code == 2 and "inputs and outputs have none" in err  # `note` has a default


def test_an_inputs_class_and_a_pydantic_return_import(work, capsys, do_import, latest):
    code, err, spec = do_import(
        work,
        {
            "m.py": IMPORTS
            + f"""
class Inputs(BaseModel):
    {TENSOR_X}

class Outputs(BaseModel):
    y: NDArray[Shape["3"], Float32] = Field(description="The result.")

class M:
    def predict(self, inputs: Inputs) -> Outputs: ...
"""
        },
        EXAMPLES,
        capsys=capsys,
    )
    assert code == 0, err
    assert spec["io"]["inputs"] == {
        "x": {"kind": "tensor", "dtype": "float32", "shape": [3], "description": None}
    }
    assert spec["io"]["outputs"] == {
        "y": {"kind": "tensor", "dtype": "float32", "shape": [3], "description": "The result."}
    }
    steps = (latest(work, "shape-model") / "code" / "_servemi_steps.py").read_text()
    assert "Inputs.model_validate(inputs, from_attributes=True)" in steps
    assert "getattr(raw, name) for name in ('y',)" in steps


def test_named_arguments_and_one_annotated_value(work, capsys, do_import, latest):
    code, err, spec = do_import(
        work,
        {
            "m.py": IMPORTS
            + f"""
class M:
    def predict(self, {TENSOR_X}, label: str) -> NDArray[Shape["3"], Float32]: ...
"""
        },
        """
        examples:
          - request: {inputs: {x: {file: examples/x.npy}, label: hi}, parameters: {}}
            response: {outputs: {predictions: {file: examples/x.npy}}}
        """,
        capsys=capsys,
    )
    assert code == 0, err
    assert set(spec["io"]["inputs"]) == {"x", "label"}
    assert spec["io"]["inputs"]["label"] == {
        "kind": "python",
        "schema": {"type": "string"},
        "description": None,
    }
    assert list(spec["io"]["outputs"]) == ["predictions"]  # a bare output is named predictions
    steps = (latest(work, "shape-model") / "code" / "_servemi_steps.py").read_text()
    assert 'return {"predictions": raw}' in steps and '"x": inputs.x' in steps


def test_a_dict_return_takes_names_and_tensor_facts_from_the_example(work, capsys, do_import, latest):
    code, err, spec = do_import(
        work,
        {"m.py": IMPORTS + f"class M:\n    def predict(self, {TENSOR_X}) -> dict: ...\n"},
        EXAMPLES,
        capsys=capsys,
    )
    assert code == 0, err
    assert spec["io"]["outputs"] == {
        "y": {"kind": "tensor", "dtype": "float32", "shape": [3], "description": None}
    }
    assert "dict(raw)" in (latest(work, "shape-model") / "code" / "_servemi_steps.py").read_text()


def test_a_python_value_in_a_dict_return_is_a_gap_with_a_suggestion(work, capsys, do_import, latest):
    code, err, _ = do_import(
        work,
        {"m.py": IMPORTS + f"class M:\n    def predict(self, {TENSOR_X}) -> dict: ...\n"},
        """
        examples:
          - request: {inputs: {x: {file: examples/x.npy}}, parameters: {}}
            response: {outputs: {tags: [a, b]}}
        """,
        capsys=capsys,
    )
    assert code == 2 and "io.outputs.tags" in err
    text = (latest(work, "shape-model") / "suggested-config.yaml").read_text()
    assert (
        "# suggested" in text and "type: array" in text.replace("[", "").replace("]", "") or "array" in text
    )


def test_every_io_kind(work, capsys, do_import):
    code, err, spec = do_import(
        work,
        {
            "m.py": """
import datetime
from typing import Literal, Optional
import pandera.pandas as pa
from pandera.typing import DataFrame, Series
from pydantic import BaseModel, Field

class Rows(pa.DataFrameModel):
    age: Series[int] = pa.Field(ge=0)
    city: Series[str] = pa.Field(isin=["a", "b"], nullable=True)
    score: Series[float]

class Point(BaseModel):
    x: float
    y: float = 0.0

class M:
    def predict(self, rows: DataFrame[Rows], point: Point, when: datetime.datetime, tag: Literal["a", "b"], maybe: Optional[int]) -> list[Point]: ...
"""
        },
        """
        examples:
          - request:
              inputs:
                rows: {age: 3, city: a, score: 1.5}
                point: {x: 1.0, y: 2.0}
                when: "2026-01-01T00:00:00+00:00"
                tag: a
                maybe: null
              parameters: {}
            response:
              outputs: {predictions: [{x: 1.0, y: 2.0}]}
        """,
        capsys=capsys,
        example=False,
    )
    assert code == 0, err
    inputs = spec["io"]["inputs"]
    assert inputs["rows"]["kind"] == "table"
    assert inputs["rows"]["columns"]["age"] == {"type": "int", "nullable": False, "minimum": 0}
    assert inputs["rows"]["columns"]["city"] == {"type": "str", "nullable": True, "enum": ["a", "b"]}
    assert inputs["point"]["schema"] == {"$ref": "#/$defs/Point"}
    assert inputs["when"]["schema"] == {"type": "string", "format": "date-time"}
    assert inputs["tag"]["schema"] == {"const": "a", "type": "string"} or inputs["tag"]["schema"]["enum"] == [
        "a",
        "b",
    ]
    assert inputs["maybe"]["schema"] == {"anyOf": [{"type": "integer"}, {"type": "null"}]}
    assert spec["$defs"]["Point"]["required"] == ["x"]
    assert spec["$defs"]["Point"]["properties"]["y"] == {"type": "number", "default": 0.0}


def test_a_type_alias_a_reexported_class_an_inherited_field_and_a_constant_bound(work, capsys, do_import):
    """R-FUNC-IMP-004: static analysis resolves what it has to."""
    code, err, spec = do_import(
        work,
        {
            "pkg/__init__.py": "from .records import Neighbour as Neighbour\n",
            "pkg/records.py": """
from typing import Annotated
from pydantic import BaseModel, Field

MAX_K = 10
Score = Annotated[float, Field(ge=0, le=1)]

class Base(BaseModel):
    label: str

class Neighbour(Base):
    distance: Score
""",
            "pkg/model.py": """
from typing import Annotated
from pydantic import BaseModel, Field
from pkg import Neighbour
from pkg.records import MAX_K

class Params(BaseModel):
    top_k: Annotated[int, Field(ge=1, le=MAX_K)] = 3

class M:
    def predict(self, text: str, parameters: Params) -> list[Neighbour]: ...
""",
        },
        """
        examples:
          - request: {inputs: {text: hi}, parameters: {}}
            response: {outputs: {predictions: [{label: a, distance: 0.5}]}}
        """,
        capsys=capsys,
        example=False,
    )
    assert code == 0, err
    assert spec["io"]["parameters"]["top_k"] == {"type": "integer", "minimum": 1, "maximum": 10, "default": 3}
    record = spec["$defs"]["Neighbour"]
    assert list(record["properties"]) == ["label", "distance"]  # inherited field first
    assert record["properties"]["distance"] == {"type": "number", "minimum": 0, "maximum": 1}


# --- what is rejected, and what is a gap -------------------------------------------------------


@pytest.fixture
def rejected(do_import):
    def rejected(work, capsys, source, expected, *, extra="", example=False):
        code, err, _ = do_import(work, {"m.py": source}, extra, capsys=capsys, example=example)
        assert code == 2, err
        assert expected in err, err
        return err

    return rejected


def test_a_dict_parameters_annotation_is_rejected(work, capsys, rejected):
    rejected(
        work,
        capsys,
        "class M:\n    def predict(self, x: str, parameters: dict) -> str: ...\n",
        "a plain dict can't be a spec's parameters",
    )


def test_a_custom_validator_is_rejected_with_its_file_and_line(work, capsys, rejected):
    source = """
from pydantic import BaseModel, field_validator

class P(BaseModel):
    k: int = 1

    @field_validator("k")
    @classmethod
    def positive(cls, value):
        return value

class M:
    def predict(self, x: str, parameters: P) -> str: ...
"""
    err = rejected(work, capsys, source, "`@field_validator` on `P.positive`")
    assert "m.py:" in err


def test_a_type_outside_the_subset_is_rejected(work, capsys, rejected):
    rejected(
        work,
        capsys,
        "class M:\n    def predict(self, x: complex) -> str: ...\n",
        "isn't one a spec can express",
    )


def test_an_arbitrary_class_annotation_is_rejected(work, capsys, rejected):
    source = """
class Thing:
    pass

class M:
    def predict(self, x: Thing) -> str: ...
"""
    rejected(work, capsys, source, "`Thing` is a class that isn't a pydantic model")


def test_an_unreadable_annotation_is_a_gap_and_a_config_file_completes_the_import(work, capsys, do_import):
    source = "class M:\n    def predict(self, x: ImageT) -> str: ...\n"
    code, err, _ = do_import(work, {"m.py": source}, capsys=capsys, example=False)
    assert code == 2 and "io.inputs.x" in err and "can't be read" in err
    fixed = """
        io:
          inputs:
            x: {kind: python, schema: {type: string}}
        examples:
          - request: {inputs: {x: hi}, parameters: {}}
            response: {outputs: {predictions: ok}}
        """
    code, err, spec = do_import(work, {"m.py": source}, fixed, capsys=capsys, example=False)
    assert code == 0, err
    assert spec["io"]["inputs"]["x"]["schema"] == {"type": "string"}


def test_a_missing_annotation_is_a_gap_filled_from_the_example_when_it_is_a_tensor(work, capsys, do_import):
    source = "class M:\n    def predict(self, x) -> str: ...\n"
    code, err, spec = do_import(
        work,
        {"m.py": source},
        """
        examples:
          - request: {inputs: {x: {file: examples/x.npy}}, parameters: {}}
            response: {outputs: {predictions: ok}}
        """,
        capsys=capsys,
    )
    assert code == 0, err
    assert spec["io"]["inputs"]["x"] == {
        "kind": "tensor",
        "dtype": "float32",
        "shape": [3],
        "description": None,
    }


def test_extract_io_false_imports_from_config_and_examples_alone(work, capsys, do_import, latest):
    """The return shape is given by `return_form`; nothing in the annotations is read."""
    source = """
from numpydantic import NDArray, Shape
class M:
    def predict(self, x: ImageT, parameters) -> Whatever: ...
"""
    config = """
        io:
          parameters: {}
        examples:
          - request: {inputs: {x: {file: examples/x.npy}}, parameters: {}}
            response: {outputs: {y: {file: examples/x.npy}}}
        """
    code, err, _ = do_import(work, {"m.py": source}, config, "--importer.extract-io", "false", capsys=capsys)
    assert code == 2 and "importer.return_form" in err
    code, err, spec = do_import(
        work,
        {"m.py": source},
        config,
        "--importer.extract-io",
        "false",
        "--importer.return-form",
        "dict",
        capsys=capsys,
    )
    assert code == 0, err
    assert spec["io"]["inputs"]["x"]["dtype"] == "float32" and list(spec["io"]["outputs"]) == ["y"]
    assert spec["model"]["inference_args"] == {}
    suggested = (latest(work, "shape-model") / "suggested-config.yaml").read_text()
    assert "\n  extract_io: false\n  return_form: dict\n" in suggested


def test_several_candidate_classes_need_an_entry(work, capsys, do_import):
    files = {
        "a.py": "class A:\n    def predict(self, x: str) -> str: ...\n",
        "b.py": "class B:\n    def predict(self, x: str) -> str: ...\n",
    }
    config = """
        examples:
          - request: {inputs: {x: hi}, parameters: {}}
            response: {outputs: {predictions: ok}}
        """
    code, err, _ = do_import(work, files, config, capsys=capsys, example=False)
    assert code == 2 and "several classes have a `predict` method (a:A, b:B)" in err
    code, err, spec = do_import(work, files, config, "--importer.entry", "b:B", capsys=capsys, example=False)
    assert code == 0, err and spec["model"]["code"]["entry"] == "b:B"


def test_an_entry_that_names_nothing_fails(work, capsys, do_import):
    files = {"a.py": "class A:\n    def predict(self, x: str) -> str: ...\n"}
    code, err, _ = do_import(work, files, "", "--importer.entry", "a:Missing", capsys=capsys, example=False)
    assert code == 2 and "module `a` has no class `Missing`" in err


def test_the_return_form_must_agree_with_the_annotation(work, capsys, do_import):
    files = {"a.py": "class A:\n    def predict(self, x: str) -> str: ...\n"}
    code, err, _ = do_import(work, files, "", "--importer.return-form", "dict", capsys=capsys, example=False)
    assert code == 2 and "importer.return_form: 'dict' but `predict` is annotated `str`" in err


def test_numpydantics_literal_shape_form_is_read_like_the_string_form(work, capsys, do_import, latest):
    """``Shape[L[3]]`` is numpydantic's other way to write ``Shape["3"]`` (several dimensions: ``L[3], L[4]``) (MVP-D-041)."""
    code, err, spec = do_import(
        work,
        {
            "m.py": IMPORTS
            + """
from typing import Literal as L


class M:
    def predict(self, x: NDArray[Shape[L[3]], Float32]) -> NDArray[Shape[L[3]], Float32]: ...
"""
        },
        """
        examples:
          - request: {inputs: {x: {file: examples/x.npy}}, parameters: {}}
            response: {outputs: {predictions: {file: examples/x.npy}}}
        """,
        capsys=capsys,
    )
    assert code == 0, err
    assert spec["io"]["inputs"]["x"]["shape"] == [3]
    assert spec["io"]["outputs"]["predictions"]["shape"] == [3]


def test_an_int_in_the_literal_form_is_a_free_dimension_to_be_stated(work, capsys, do_import):
    code, err, _ = do_import(
        work,
        {
            "m.py": IMPORTS
            + """
from typing import Literal as L


class M:
    def predict(self, x: NDArray[Shape[L[784], int], Float32]) -> NDArray[Shape[L[2]], Float32]: ...
"""
        },
        """
        examples:
          - request: {inputs: {x: {file: examples/x.npy}}, parameters: {}}
            response: {outputs: {predictions: {file: examples/x.npy}}}
        """,
        capsys=capsys,
    )
    assert code != 0
    assert "io.inputs.x" in err and "isn't a fixed size" in err and "state its name, min and max" in err


def test_artifacts_with_an_init_that_doesnt_take_artifact_paths_say_what_to_declare(work, capsys, do_import):
    """MVP-D-042: a model that lists artifacts but can't receive them is told the signature."""
    code, err, _ = do_import(
        work,
        {
            "m.py": IMPORTS
            + f"""
class M:
    def __init__(self, inference_args): ...

    def predict(self, {TENSOR_X}) -> NDArray[Shape["3"], Float32]: ...
""",
            "weights.bin": "w",
        },
        """
        examples:
          - request: {inputs: {x: {file: examples/x.npy}}, parameters: {}}
            response: {outputs: {predictions: {file: examples/x.npy}}}
        """,
        "--artifacts.weights.source",
        "bundled",
        "--artifacts.weights.path",
        "weights.bin",
        capsys=capsys,
    )
    assert code == 2
    assert "doesn't take `artifact_paths`" in err
    assert "__init__(self, artifact_paths, inference_args)" in err


@pytest.mark.parametrize(
    "default",
    [
        'Path("weights.bin")',
        'Field(Path("weights.bin"), description="W")',
        'Field(default=Path("weights.bin"))',
    ],
)
def test_a_relative_path_default_suggests_the_artifact(work, capsys, do_import, latest, default):
    """MVP-D-043: the default of an `artifact_paths` field is a suggestion, never a fact."""
    code, err, _ = do_import(
        work,
        {
            "m.py": IMPORTS
            + f"""
from pathlib import Path


class Paths(BaseModel):
    weights: Path = {default}


class M:
    def __init__(self, artifact_paths: Paths): ...

    def predict(self, {TENSOR_X}) -> NDArray[Shape["3"], Float32]: ...
""",
            "weights.bin": "abc",
        },
        EXAMPLES,
        capsys=capsys,
    )
    assert code == 2 and "artifacts.weights" in err
    text = (latest(work, "shape-model") / "suggested-config.yaml").read_text()
    assert "weights:" in text and "file://" in text and "weights.bin" in text
    assert "size: 3" in text and "sha256: ba7816bf" in text and text.count("# suggested") >= 3


def test_a_default_that_is_not_in_the_model_directory_is_not_suggested(work, capsys, do_import, latest):
    code, err, _ = do_import(
        work,
        {
            "m.py": IMPORTS
            + f"""
from pathlib import Path


class Paths(BaseModel):
    weights: Path = Path("../elsewhere.bin")


class M:
    def __init__(self, artifact_paths: Paths): ...

    def predict(self, {TENSOR_X}) -> NDArray[Shape["3"], Float32]: ...
"""
        },
        EXAMPLES,
        capsys=capsys,
    )
    assert code == 2
    assert "file://" not in (latest(work, "shape-model") / "suggested-config.yaml").read_text()


def test_a_several_dimension_string_shape_is_read(work, capsys, do_import):
    """`Shape["3, 4"]` reaches the importer as a tuple of strings, split at its comma."""
    code, err, _ = do_import(
        work,
        {
            "m.py": IMPORTS
            + """
class M:
    def predict(self, x: NDArray[Shape["3, 4"], Float32]) -> NDArray[Shape["3"], Float32]: ...
"""
        },
        """
        examples:
          - request: {inputs: {x: {file: examples/x.npy}}, parameters: {}}
            response: {outputs: {predictions: {file: examples/x.npy}}}
        """,
        capsys=capsys,
    )
    # read as shape [3, 4]: the only complaint is that the one-dimension example file disagrees
    assert "the code says rank 2 (shape [3, 4])" in err and "isn't a fixed size" not in err


def test_a_complete_io_without_examples_suggests_one_with_files_in_the_workspace(
    work, capsys, do_import, latest, run
):
    """MVP-D-044: zero-filled tensors and the smallest python values, as a reference to files import wrote."""
    code, err, _ = do_import(
        work,
        {
            "m.py": IMPORTS
            + """
class M:
    def predict(self, x: NDArray[Shape["3, 4"], Float32], label: str) -> NDArray[Shape["3"], Float32]: ...
"""
        },
        "",
        capsys=capsys,
        example=False,
    )
    assert code == 2 and "examples" in err
    workspace = latest(work, "shape-model")
    text = (workspace / "suggested-config.yaml").read_text()
    assert "# examples:" in text and "# suggested" in text and "label: ''" in text
    written = workspace / "examples" / "x.npy"
    assert written.read_bytes()[:6] == b"\x93NUMPY" and len(written.read_bytes()) == 128 + 3 * 4 * 4
    # passing the suggestion back: the file is copied in and the spec holds a relative path
    config = work / "again.yaml"
    config.write_text(
        f"examples:\n  - request: {{inputs: {{x: {{file: {written}}}, label: ''}}, parameters: {{}}}}\n"
    )
    code, _, err = run(
        ["import", "python", work / "model", "--config", work / "config.yaml", "--config", config], capsys
    )
    assert code == 0, err
    spec = to_plain(load_yaml_file(latest(work, "shape-model") / "spec.yaml"))
    assert spec["examples"][0]["request"]["inputs"]["x"]["file"] == "examples/x.npy"
    assert (latest(work, "shape-model") / "examples" / "x.npy").is_file()


def test_an_absolute_example_path_outside_the_specs_directory_is_refused(work, capsys, do_import, tmp_path):
    outside = tmp_path / "x.npy"
    outside.write_bytes(b"x")
    config = work / "outside.yaml"
    config.write_text(f"examples:\n  - request: {{inputs: {{x: {{file: {outside}}}}}, parameters: {{}}}}\n")
    code, err, _ = do_import(
        work,
        {
            "m.py": IMPORTS
            + f'\nclass M:\n    def predict(self, {TENSOR_X}) -> NDArray[Shape["3"], Float32]: ...\n'
        },
        "",
        "--config",
        config,
        capsys=capsys,
        example=False,
    )
    assert code == 2 and "is outside the model directory and the specs directory" in err


def test_a_python_input_with_a_constraint_the_suggestion_cant_meet_gets_no_example(
    work, capsys, do_import, latest
):
    from servemi.importing.example_suggestion import minimal_value

    assert minimal_value({"type": "string", "minLength": 2}) == (True, "xx")
    assert minimal_value({"type": "string", "pattern": "^a+$"}) == (False, None)
    assert minimal_value({"type": "integer", "maximum": 3}) == (False, None)


def _fake_venv(
    root,
    version="3.12.3",
    packages=(("numpy", "2.0.1+cpu", "numpy"), ("unused-thing", "1.0", "unused_thing")),
):
    """A virtual environment holding ``packages``: (name, version, top-level module, or None for a
    package that lists its files in RECORD only)."""
    root.mkdir(parents=True, exist_ok=True)
    (root / "pyvenv.cfg").write_text(f"home = /usr/bin\nversion = {version}\n")
    site = root / "lib" / f"python{version.rsplit('.', 1)[0]}" / "site-packages"
    for name, release, top in packages:
        info = site / f"{name.replace('-', '_')}-{release}.dist-info"
        info.mkdir(parents=True)
        (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {name}\nVersion: {release}\n")
        if top is None:
            module = name.replace("-", "_")
            (info / "RECORD").write_text(f"{module}/__init__.py,sha256=x,1\n{info.name}/METADATA,,\n")
        else:
            (info / "top_level.txt").write_text(top + "\n")


def _venv_import(work, run, write_files, venv, *, model_files=None):
    """Import a model that imports numpy with ``--importer.venv``; the failed run's suggested config."""
    files = {
        "m.py": IMPORTS
        + """
import numpy as np


class M:
    def predict(self, x: NDArray[Shape["3"], Float32]) -> NDArray[Shape["3"], Float32]: ...
"""
    }
    model = write_files(work / "model", {**files, **(model_files or {})})
    config = work / "c.yaml"
    config.write_text(
        "metadata: {name: shape-model, version: 1.0.0, description: d, authors: [{name: A}], license: MIT, source: https://e.org}\n"
    )
    return model, config


def test_a_venv_suggests_the_python_range_and_the_imported_packages(work, capsys, run, write_files, latest):
    """MVP-D-046: `importer.venv` is read from its files, and only suggests."""
    _fake_venv(work / "env")
    model, config = _venv_import(work, run, write_files, work / "env")
    code, _, err = run(
        ["import", "python", model, "--config", config, "--importer.venv", work / "env"], capsys
    )
    assert code == 2
    text = (latest(work, "shape-model") / "suggested-config.yaml").read_text()
    assert ">=3.12,<3.13" in text
    assert "numpy==2.0.1" in text and "unused" not in text and "+cpu" not in text


def test_a_path_that_is_not_a_venv_fails_naming_the_setting(work, capsys, run, write_files):
    model = write_files(
        work / "model",
        {
            "m.py": IMPORTS
            + '\nclass M:\n    def predict(self, x: NDArray[Shape["3"], Float32]) -> NDArray[Shape["3"], Float32]: ...\n'
        },
    )
    (work / "plain").mkdir()
    config = work / "c.yaml"
    config.write_text("metadata: {name: shape-model}\n")
    code, _, err = run(
        ["import", "python", model, "--config", config, "--importer.venv", work / "plain"], capsys
    )
    assert code == 2 and "importer.venv" in err and "is not a virtual environment" in err


def test_a_package_that_lists_its_files_in_record_only_is_found(work, capsys, run, write_files, latest):
    _fake_venv(work / "env", packages=(("numpy", "2.0.1", None),))
    model, config = _venv_import(work, run, write_files, work / "env")
    code, _, _ = run(["import", "python", model, "--config", config, "--importer.venv", work / "env"], capsys)
    assert code == 2
    assert "numpy==2.0.1" in (latest(work, "shape-model") / "suggested-config.yaml").read_text()


def test_a_venv_inside_the_model_directory_is_read_but_not_copied_or_scanned(
    work, capsys, run, write_files, latest
):
    model, config = _venv_import(work, run, write_files, None)
    _fake_venv(model / "venv")
    (model / "venv" / "lib" / "python3.12" / "site-packages" / "numpy.py").write_text("import unused_thing\n")
    code, _, _ = run(
        ["import", "python", model, "--config", config, "--importer.venv", model / "venv"], capsys
    )
    assert code == 2
    text = (latest(work, "shape-model") / "suggested-config.yaml").read_text()
    assert "numpy==2.0.1" in text and "unused" not in text  # the venv's own files aren't the model's imports


def test_a_venv_below_python_3_11_warns_and_suggests_no_range(work, capsys, run, write_files, latest):
    _fake_venv(work / "env", version="3.10.4")
    model, config = _venv_import(work, run, write_files, work / "env")
    code, _, err = run(
        ["import", "python", model, "--config", config, "--importer.venv", work / "env"], capsys
    )
    assert code == 2
    assert "below ServeMI's 3.11" in err
    assert ">=3.10" not in (latest(work, "shape-model") / "suggested-config.yaml").read_text()


def test_a_venv_with_nothing_the_code_imports_warns_and_suggests_no_dependencies(
    work, capsys, run, write_files, latest
):
    _fake_venv(work / "env", packages=(("unused-thing", "1.0", "unused_thing"),))
    model, config = _venv_import(work, run, write_files, work / "env")
    code, _, err = run(
        ["import", "python", model, "--config", config, "--importer.venv", work / "env"], capsys
    )
    assert code == 2
    assert "has no installed package that the code imports" in err
    assert "dependencies: []" not in (latest(work, "shape-model") / "suggested-config.yaml").read_text()


def test_an_undescribed_io_field_is_written_as_null_and_warned_about(work, capsys, do_import):
    """MVP-D-048: the spec shows what has no description; the import says so."""
    code, err, spec = do_import(
        work,
        {
            "m.py": IMPORTS
            + """
class Inputs(BaseModel):
    x: NDArray[Shape["3"], Float32] = Field(description="Three numbers")


class M:
    def predict(self, inputs: Inputs) -> NDArray[Shape["3"], Float32]: ...
"""
        },
        """
        examples:
          - request: {inputs: {x: {file: examples/x.npy}}, parameters: {}}
            response: {outputs: {predictions: {file: examples/x.npy}}}
        """,
        capsys=capsys,
    )
    assert code == 0, err
    assert spec["io"]["inputs"]["x"]["description"] == "Three numbers"
    assert spec["io"]["outputs"]["predictions"]["description"] is None
    assert "WARNING: io.outputs.predictions: no description (set io.outputs.predictions.description)" in err
    assert (
        "io.inputs.x: no description" not in err and "default: io.outputs.predictions.description" not in err
    )


def test_a_venv_in_the_model_directory_is_found_without_being_named(work, capsys, run, write_files, latest):
    """MVP-D-064: `.venv`, then `venv`, are read when `importer.venv` isn't set, and the path is written down."""
    model, config = _venv_import(work, run, write_files, None)
    _fake_venv(model / "venv", version="3.11.9")
    _fake_venv(model / ".venv")
    code, _, err = run(["import", "python", model, "--config", config], capsys)
    assert code == 2
    assert "using the virtual environment at" in err and ".venv; set importer.venv to choose another" in err
    text = (latest(work, "shape-model") / "suggested-config.yaml").read_text()
    assert ">=3.12,<3.13" in text and "numpy==2.0.1" in text  # `.venv` first
    assert f"venv: {model}/.venv" in text and "# extracted" in text


def test_the_second_name_is_used_when_the_first_is_missing(work, capsys, run, write_files, latest):
    model, config = _venv_import(work, run, write_files, None)
    _fake_venv(model / "venv")
    assert run(["import", "python", model, "--config", config], capsys)[0] == 2
    assert f"venv: {model}/venv" in (latest(work, "shape-model") / "suggested-config.yaml").read_text()


def test_a_named_venv_wins_over_the_one_in_the_directory(work, capsys, run, write_files, latest):
    model, config = _venv_import(work, run, write_files, None)
    _fake_venv(model / ".venv", version="3.11.9")
    _fake_venv(work / "env")
    code, _, err = run(
        ["import", "python", model, "--config", config, "--importer.venv", work / "env"], capsys
    )
    assert code == 2 and "using the virtual environment" not in err
    assert ">=3.12,<3.13" in (latest(work, "shape-model") / "suggested-config.yaml").read_text()


def test_a_directory_without_a_pyvenv_cfg_is_not_a_venv(work, capsys, run, write_files, latest):
    model, config = _venv_import(work, run, write_files, None)
    (model / ".venv").mkdir()
    code, _, err = run(["import", "python", model, "--config", config], capsys)
    assert code == 2 and "virtual environment" not in err
    assert "numpy==" not in (latest(work, "shape-model") / "suggested-config.yaml").read_text()


def test_the_suggested_config_shows_a_template_for_every_empty_or_unset_structure(
    work, capsys, run, write_files, latest
):
    """MVP-D-065: each template is a commented line, marked `# template`, that can be uncommented alone."""
    model, config = _venv_import(work, run, write_files, None)
    assert run(["import", "python", model, "--config", config], capsys)[0] == 2
    text = (latest(work, "shape-model") / "suggested-config.yaml").read_text()
    lines = [line for line in text.splitlines() if line.rstrip().endswith("# template")]
    assert lines and all(line.startswith("#") for line in lines)
    for shown in (
        "tags: [<tag>]",
        "citation: <citation>",
        "apt: [<package>]",
        "dependencies: [<requirement>]",
        "artifacts: {<name>: {source: <url>, sha256: <sha256>, size: <bytes>}}",
        "$defs: {<Name>: {type: object",
        "parameters: {<name>: {type: <type>, default: <default>}}",
        "{kind: python, schema: {type: <type>}}",
        "{kind: tensor, dtype: <dtype>, shape: [<size>]}",
        "{kind: table, columns: {<column>: {type: <type>, nullable: false}}}",
    ):
        assert any(shown in line for line in lines), shown


def test_a_short_shape_gets_its_long_form_beside_it():
    from servemi.importing.suggested import SHAPE_TEMPLATE, Branch, Leaf, _templates

    shape = Branch({"shape": [Leaf([3], "extracted")]})
    root = Branch({"io": [Branch({"inputs": [Branch({"x": [Branch({"shape": shape.children["shape"]})]})]})]})
    _templates(root)
    entries = root.children["io"][0].children["inputs"][0].children["x"][0].children["shape"]
    assert [e.tag for e in entries][-1] == "template" and entries[-1].value.text == SHAPE_TEMPLATE


def test_a_template_filled_in_nowhere_is_not_a_valid_value(tmp_path):
    from servemi_spec.names import check_kebab_name

    for placeholder in ("<name>", "<Name>"):
        with pytest.raises(ValueError):
            check_kebab_name(placeholder, 64)
