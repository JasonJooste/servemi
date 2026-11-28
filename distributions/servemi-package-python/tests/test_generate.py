"""The generated source of a Python package (MVP-V-008): contents, determinism, formatting."""

from __future__ import annotations

import ast
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from servemi_package_python.generate import all_dependencies, runtime_dependencies, source_hash
from servemi_spec._runtime.yamlconf import load_yaml_file, to_plain

CORPORA = ["knn-model", "echo-model", "minimal", "table-model"]
RUFF_CONFIG = Path(__file__).parents[3] / "tests" / "e2e" / "ruff-generated.toml"


def package_dir(out: Path, name: str) -> Path:
    return out / "src" / name.replace("-", "_")


def rendered_files(out: Path) -> list[Path]:
    """The files ServeMI renders: what the generated-code checks apply to (MVP-V-009)."""
    root = next((out / "src").iterdir())
    names = ["__init__.py", "__main__.py", "_schema.py", "_settings.py", "tests/test_examples.py"]
    return [root / n for n in names] + [root / "_model" / "_servemi_steps.py"]


def module_of(out: Path) -> str:
    return next((out / "src").iterdir()).name


def ruff(*args: str) -> subprocess.CompletedProcess[str]:
    command = shutil.which("ruff") or str(Path(sys.executable).with_name("ruff"))
    return subprocess.run([command, *args], capture_output=True, text=True, check=False)


@pytest.mark.parametrize("corpus", CORPORA)
def test_every_python_file_compiles(workspaces, generate, corpus):
    _, _, out = generate(workspaces(corpus))
    for path in out.rglob("*.py"):
        ast.parse(path.read_text(), filename=str(path))


@pytest.mark.parametrize("corpus", CORPORA)
def test_rendered_files_pass_ruff(workspaces, generate, corpus):
    _, _, out = generate(workspaces(corpus))
    files = [str(p) for p in rendered_files(out)]
    first_party = f'lint.isort.known-first-party=["{module_of(out)}"]'
    check = ruff("check", "--config", str(RUFF_CONFIG), "--config", first_party, "--no-cache", *files)
    assert check.returncode == 0, check.stdout + check.stderr
    fmt = ruff("format", "--check", "--diff", "--config", str(RUFF_CONFIG), "--no-cache", *files)
    assert fmt.returncode == 0, fmt.stdout + fmt.stderr


@pytest.mark.parametrize("corpus", CORPORA)
def test_generating_twice_gives_identical_source(workspaces, generate, corpus):
    workspace = workspaces(corpus)
    _, _, first = generate(workspace, "one")
    _, _, second = generate(workspace, "two")
    files = sorted(p.relative_to(first) for p in first.rglob("*") if p.is_file())
    assert files == sorted(p.relative_to(second) for p in second.rglob("*") if p.is_file())
    for path in files:
        assert (first / path).read_bytes() == (second / path).read_bytes(), path
    assert source_hash(first) == source_hash(second)


def test_the_source_hash_leaves_out_the_sidecars_and_the_build_record(workspaces, generate):
    _, _, out = generate(workspaces("knn-model"))
    before = source_hash(out)
    package = package_dir(out, "knn-model")
    (package / "_servemi" / "build.json").write_text("{}\n")
    (package / "_servemi" / "spec-provenance.yaml").write_text("meta: changed\n")
    (package / "_servemi" / "package-config-provenance.yaml").write_text("meta: changed\n")
    assert source_hash(out) == before
    (package / "_servemi" / "spec.yaml").write_text("changed\n")
    assert source_hash(out) != before


def test_the_provenance_sidecars_are_copied_verbatim(workspaces, generate, tmp_path):
    workspace = workspaces("knn-model")
    _, _, out = generate(workspace)
    servemi = package_dir(out, "knn-model") / "_servemi"
    assert (servemi / "spec-provenance.yaml").read_bytes() == (
        workspace / "spec-provenance.yaml"
    ).read_bytes()
    assert (servemi / "package-config-provenance.yaml").read_text().startswith("meta:")


def test_the_layout_of_a_python_package(workspaces, generate):
    _, _, out = generate(workspaces("knn-model"))
    package = package_dir(out, "knn-model")
    files = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
    for expected in [
        "pyproject.toml",
        "README.md",
        "src/knn_model/__init__.py",
        "src/knn_model/__main__.py",
        "src/knn_model/_schema.py",
        "src/knn_model/_settings.py",
        "src/knn_model/_manifest.json",
        "src/knn_model/_yamlconf.py",
        "src/knn_model/_codec_json.py",
        "src/knn_model/_model/__init__.py",
        "src/knn_model/_model/knn/model.py",
        "src/knn_model/_model/_servemi_steps.py",
        "src/knn_model/_bundled/labels.json",
        "src/knn_model/_examples/examples.json",
        "src/knn_model/_examples/first-features.npy",
        "src/knn_model/_servemi/spec.yaml",
        "src/knn_model/_servemi/package-config.yaml",
        "src/knn_model/_servemi/pylock.toml",
        "src/knn_model/_servemi/spec-provenance.yaml",
        "src/knn_model/_servemi/package-config-provenance.yaml",
        "src/knn_model/_servemi/build.json",
        "src/knn_model/tests/test_examples.py",
    ]:
        assert expected in files, expected
    assert package.is_dir()


def test_runtime_files_are_copied_byte_for_byte_with_their_header(workspaces, generate):
    import servemi_codecs
    import servemi_spec

    _, _, out = generate(workspaces("knn-model"))
    package = package_dir(out, "knn-model")
    yamlconf = Path(servemi_spec.__file__).parent / "_runtime" / "yamlconf.py"
    codec = Path(servemi_codecs.__file__).parent / "_runtime" / "codec_json.py"
    assert (package / "_yamlconf.py").read_bytes() == yamlconf.read_bytes()
    assert (package / "_codec_json.py").read_bytes() == codec.read_bytes()
    assert (package / "_yamlconf.py").read_text().startswith("# SPDX-License-Identifier: MIT-0\n")


def test_rendered_files_carry_no_licence_header(workspaces, generate):
    _, _, out = generate(workspaces("knn-model"))
    for path in [*rendered_files(out), out / "README.md", out / "pyproject.toml"]:
        assert "SPDX" not in path.read_text(), path


def test_nothing_rendered_names_the_servemi_version(workspaces, generate):
    from servemi import __version__

    _, _, out = generate(workspaces("knn-model"))
    for path in out.rglob("*"):
        if path.is_file() and path.name != "build.json" and path.suffix != ".npy":
            assert f"ServeMI {__version__}" not in path.read_text(errors="ignore"), path


def test_user_imports_are_rewritten_under_the_private_package(workspaces, generate):
    _, _, out = generate(workspaces("knn-model"))
    model = package_dir(out, "knn-model") / "_model" / "knn" / "model.py"
    text = model.read_text()
    assert "from knn_model._model.knn.util import helper" in text
    assert "from knn_model._model.knn import util as util" in text
    assert "from knn_model._model import knn\n" in text
    assert "import os\n" in text
    steps = (package_dir(out, "knn-model") / "_model" / "_servemi_steps.py").read_text()
    assert "from knn_model._model.knn.model import KnnModel" in steps


def test_pyproject(workspaces, generate):
    spec, config, out = generate(workspaces("knn-model"))
    data = tomllib.loads((out / "pyproject.toml").read_text())
    project = data["project"]
    assert project["name"] == "knn-model" and project["version"] == "1.0.0"
    assert project["license"] == "MIT"
    assert project["requires-python"] == ">=3.11"
    assert project["dependencies"] == all_dependencies(spec)
    assert "numpy>=1.26" in project["dependencies"] and "pandera>=0.24,<1" not in project["dependencies"]
    assert not any(d.startswith("numpydantic") for d in project["dependencies"])  # MVP-D-049
    assert project["scripts"] == {"knn-model": "knn_model._cli:main"}
    marker = 'python_full_version >= "3.12" and python_full_version < "3.13"'
    assert project["optional-dependencies"]["pinned"] == [
        f"numpy==2.5.5; {marker}",
        f"Pydantic==2.14.4; {marker}",
    ]
    assert project["optional-dependencies"]["test"] == ["pytest"]
    assert project["authors"] == [{"name": "Ada Example", "email": "ada@example.org"}]
    assert data["build-system"]["requires"] == ["hatchling>=1.27"]
    assert data["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"] == ["src/knn_model"]


def test_a_table_model_depends_on_pandas_and_pandera(workspaces, generate):
    spec, _, out = generate(workspaces("table-model"))
    dependencies = tomllib.loads((out / "pyproject.toml").read_text())["project"]["dependencies"]
    assert "pandas>=2.1" in dependencies and "pandera>=0.24,<1" in dependencies
    assert "numpy>=1.26" in dependencies  # this spec also has a tensor field
    assert all_dependencies(spec) == dependencies


def test_schema_has_one_attribute_per_field(workspaces, generate):
    _, _, out = generate(workspaces("knn-model"))
    text = (package_dir(out, "knn-model") / "_schema.py").read_text()
    assert re.search(r"Annotated\[\s*np\.ndarray,\s*WireTensor\(", text)
    assert "NDArray" not in text and "numpydantic" not in text
    assert "class Neighbour(_Closed):" in text
    assert "top_k: Annotated[int, Field(ge=1)] = 3" in text
    assert "neighbours: list[Neighbour]" in text and "neighbours: list[list[Neighbour]]" in text
    assert "leaf_size" in text and "device: str" in text
    assert "weights: Path" in text and "labels: Path" in text


def test_the_manifest_lists_where_to_get_each_artifact(workspaces, generate):
    spec, config, out = generate(workspaces("knn-model"))
    manifest = json.loads((package_dir(out, "knn-model") / "_manifest.json").read_text())
    weights = manifest["artifacts"]["weights"]
    assert weights["kind"] == "file" and weights["filename"] == "weights.npy"
    assert weights["sources"] == [
        "https://example.org/knn/v1/weights.npy",
        f"file:///archive/artifacts/sha256/{weights['sha256']}",
    ]
    labels = manifest["artifacts"]["labels"]
    assert labels == {
        "kind": "bundled",
        "path": "_bundled/labels.json",
        "sha256": hashlib.sha256(b"content of labels\n").hexdigest(),
        "size": len(b"content of labels\n"),
    }


def test_examples_json_points_at_the_copied_files(workspaces, generate):
    _, _, out = generate(workspaces("knn-model"))
    examples = json.loads((package_dir(out, "knn-model") / "_examples" / "examples.json").read_text())
    assert examples[1]["request"]["inputs"]["features"]["file"] == "first-features.npy"
    assert (package_dir(out, "knn-model") / "_examples" / "first-features.npy").is_file()


def test_the_embedded_documents_are_the_inputs(workspaces, generate):
    workspace = workspaces("knn-model")
    _, config, out = generate(workspace)
    servemi = package_dir(out, "knn-model") / "_servemi"
    assert (servemi / "spec.yaml").read_bytes() == (workspace / "spec.yaml").read_bytes()
    embedded = to_plain(load_yaml_file(servemi / "package-config.yaml"))
    assert embedded["package"]["name"] == "knn-model" and "integrity" in embedded
    build = json.loads((servemi / "build.json").read_text())
    spec = to_plain(load_yaml_file(workspace / "spec.yaml"))
    assert build["spec_hash"] == spec["integrity"]["spec"]
    assert build["package_config_hash"] == embedded["integrity"]["package_config"]
    assert build["lock_hash"] == hashlib.sha256((servemi / "pylock.toml").read_bytes()).hexdigest()


def test_a_name_that_shadows_a_model_attribute_gets_an_alias(workspaces, generate, tmp_path):
    from servemi_package_python.schema import schema_context  # noqa: F401  (import check)

    _, _, out = generate(workspaces("echo-model"))
    assert (package_dir(out, "echo-model") / "_schema.py").is_file()


def test_package_name_overrides_module_and_wrapper(workspaces, generate):
    _, _, out = generate(workspaces("knn-model"), package={"name": "knn-two"})
    init = (out / "src" / "knn_two" / "__init__.py").read_text()
    assert "class KnnTwo(Wrapper[KnnTwoConfig]):" in init
    assert tomllib.loads((out / "pyproject.toml").read_text())["project"]["scripts"] == {
        "knn-two": "knn_two._cli:main"
    }


def test_existing_output_is_replaced(workspaces, generate, tmp_path):
    workspace = workspaces("knn-model")
    _, _, out = generate(workspace)
    (out / "stale.txt").write_text("old")
    generate(workspace)
    assert not (out / "stale.txt").exists()


def test_pins_carry_the_python_the_lock_was_resolved_for_and_no_local_version(tmp_path):
    from servemi_package_python.generate import _pins

    lock = tmp_path / "pylock.toml"
    lock.write_text(
        'lock-version = "1.0"\n\n[[packages]]\nname = "torch"\nversion = "2.4.0+cpu"\n\n'
        '[[packages]]\nname = "numpy"\nversion = "2.1.0"\n\n'
        '[tool.servemi.inputs]\npython = "3.12.7"\n'
    )
    marker = 'python_full_version >= "3.12.7" and python_full_version < "3.13"'
    assert _pins(lock, "3.12") == [f"numpy==2.1.0; {marker}", f"torch==2.4.0; {marker}"]


def test_the_readme_has_both_install_commands_the_tested_combination_and_the_model_card(workspaces, generate):
    spec, config, out = generate(workspaces("knn-model"))
    text = (out / "README.md").read_text()
    assert "```\npip install knn-model\n```" in text
    assert "```\nuv tool install 'knn-model[pinned]'\n```" in text
    assert f"Tested with Python {config.target.python} on Linux x86_64" in text
    card = text[text.index("## Model card") :]
    assert f"- License: {spec.metadata.license}" in card and f"- Source: {spec.metadata.source}" in card
    assert "- Author: Ada Example" in card and spec.metadata.description in card
    assert "--extra-index-url" not in text


def test_the_readme_adds_the_accelerator_index_when_the_spec_has_one(workspaces, generate):
    _, _, out = generate(workspaces("table-model"))
    text = (out / "README.md").read_text()
    assert "pip install table-model-cpu --extra-index-url https://download.pytorch.org/whl/cpu\n" in text
    assert (
        "uv tool install 'table-model-cpu[pinned]' --extra-index-url https://download.pytorch.org/whl/cpu\n"
        in text
    )


def test_a_scalar_tensor_is_an_array_of_any_rank_in_the_schema(workspaces, generate):
    """``WireTensor`` checks the rank, so a zero-dimension tensor needs no special annotation."""
    _, _, out = generate(workspaces("table-model"))
    (schema,) = out.rglob("_schema.py")
    assert "np.ndarray" in schema.read_text()


def _top_level_imports(path: Path) -> set[str]:
    """The top-level packages a module imports at module level (not lazily, not under ``try``)."""
    found: set[str] = set()
    for node in ast.parse(path.read_text()).body:
        if isinstance(node, ast.Import):
            found |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.add(node.module.split(".")[0])
    return found


#: The import name of each third-party library the generated runtime may use, and its distribution.
LIBRARIES = {
    "numpy": "numpy",
    "pandas": "pandas",
    "pandera": "pandera",
    "pydantic": "pydantic",
    "pydantic_settings": "pydantic-settings",
    "ruamel": "ruamel.yaml",
}


@pytest.mark.parametrize("corpus", CORPORA)
def test_the_requirements_are_exactly_the_libraries_the_generated_code_imports(workspaces, generate, corpus):
    """MVP-D-049: nothing imported at module level is undeclared, and nothing declared is unused."""
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name

    spec, _, out = generate(workspaces(corpus))
    package = package_dir(out, spec.name)
    own = [
        p for p in package.rglob("*.py") if "_model" not in p.parts
    ]  # the user's code is the spec's concern
    imported = set().union(*(_top_level_imports(p) for p in own)) & set(LIBRARIES)
    declared = {canonicalize_name(Requirement(d).name) for d in all_dependencies(spec)}
    needed = {canonicalize_name(LIBRARIES[name]) for name in imported}
    assert needed <= declared, f"imported but not required: {sorted(needed - declared)}"
    runtime = {canonicalize_name(Requirement(d).name) for d in runtime_dependencies(spec)}
    assert runtime <= needed, f"required but never imported: {sorted(runtime - needed)}"
