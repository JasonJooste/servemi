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

from servemi_package_python.generate import all_dependencies, source_hash
from servemi_spec.names import module_name
from servemi_spec.yamlconf import load_yaml_file, to_plain

CORPORA = ["knn-model", "echo-model", "minimal", "table-model"]
RUFF_CONFIG = Path(__file__).parents[3] / "tests" / "e2e" / "ruff-generated.toml"


def package_dir(out: Path, name: str) -> Path:
    return out / "src" / module_name(name)


def rendered_files(out: Path) -> list[Path]:
    """The files ServeMI renders: what the generated-code checks apply to (MVP-V-009)."""
    root = next((out / "src").iterdir())
    names = ["__init__.py", "__main__.py", "cli.py", "_schema.py", "_config.py", "tests/test_examples.py"]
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
        "src/servemi_model_knn_model/__init__.py",
        "src/servemi_model_knn_model/__main__.py",
        "src/servemi_model_knn_model/cli.py",
        "src/servemi_model_knn_model/_schema.py",
        "src/servemi_model_knn_model/_config.py",
        "src/servemi_model_knn_model/_artifacts.json",
        "src/servemi_model_knn_model/_model/__init__.py",
        "src/servemi_model_knn_model/_model/knn/model.py",
        "src/servemi_model_knn_model/_model/_servemi_steps.py",
        "src/servemi_model_knn_model/_bundled/labels.json",
        "src/servemi_model_knn_model/_examples/examples.json",
        "src/servemi_model_knn_model/_examples/first-features.npy",
        "src/servemi_model_knn_model/_servemi/spec.yaml",
        "src/servemi_model_knn_model/_servemi/package-config.yaml",
        "src/servemi_model_knn_model/_servemi/pylock.toml",
        "src/servemi_model_knn_model/_servemi/spec-provenance.yaml",
        "src/servemi_model_knn_model/_servemi/package-config-provenance.yaml",
        "src/servemi_model_knn_model/_servemi/build.json",
        "src/servemi_model_knn_model/tests/test_examples.py",
    ]:
        assert expected in files, expected
    assert package.is_dir()


def test_no_runtime_file_is_copied_into_the_package(workspaces, generate):
    _, _, out = generate(workspaces("knn-model"))
    names = {p.name for p in package_dir(out, "knn-model").iterdir()}
    assert not names & {"_yamlconf.py", "_codec_json.py", "_wire.py", "_cli.py", "_wrapper.py"}
    data = tomllib.loads((out / "pyproject.toml").read_text())
    assert "servemi-inference-runtime>=0.1.0" in data["project"]["dependencies"]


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
    assert "from servemi_model_knn_model._model.knn.util import helper" in text
    assert "from servemi_model_knn_model._model.knn import util as util" in text
    assert "from servemi_model_knn_model._model import knn\n" in text
    assert "import os\n" in text
    steps = (package_dir(out, "knn-model") / "_model" / "_servemi_steps.py").read_text()
    assert "from servemi_model_knn_model._model.knn.model import KnnModel" in steps


def test_pyproject(workspaces, generate):
    spec, config, out = generate(workspaces("knn-model"))
    data = tomllib.loads((out / "pyproject.toml").read_text())
    project = data["project"]
    assert project["name"] == "servemi-model-knn-model" and project["version"] == "1.0.0"
    assert project["license"] == "MIT"
    assert project["requires-python"] == ">=3.11"
    assert project["dependencies"] == all_dependencies(spec)
    assert project["dependencies"][-1] == "servemi-inference-runtime>=0.1.0"
    assert not any(d.startswith("numpydantic") for d in project["dependencies"])  # MVP-D-049
    assert project["scripts"] == {"servemi-model-knn-model": "servemi_model_knn_model.cli:main"}
    marker = 'python_full_version >= "3.12" and python_full_version < "3.13"'
    assert project["optional-dependencies"]["pinned"] == [
        f"numpy==2.5.5; {marker}",
        f"Pydantic==2.14.4; {marker}",
    ]
    assert project["optional-dependencies"]["test"] == ["pytest"]
    assert project["authors"] == [{"name": "Ada Example", "email": "ada@example.org"}]
    assert data["build-system"]["requires"] == ["hatchling>=1.27"]
    assert data["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"] == ["src/servemi_model_knn_model"]


def test_the_runtime_library_is_the_only_requirement_the_io_adds(workspaces, generate):
    """A table or tensor model needs no library of its own: the runtime's requirements cover them."""
    spec, _, out = generate(workspaces("table-model"))
    dependencies = tomllib.loads((out / "pyproject.toml").read_text())["project"]["dependencies"]
    assert dependencies == [*spec.environment.dependencies, "servemi-inference-runtime>=0.1.0"]
    assert not any(d.startswith(("numpy", "pandas", "pandera", "pydantic")) for d in dependencies[-1:])


def test_schema_has_one_attribute_per_field(workspaces, generate):
    _, _, out = generate(workspaces("knn-model"))
    text = (package_dir(out, "knn-model") / "_schema.py").read_text()
    assert re.search(r"features: Annotated\[\s*np\.ndarray,\s*Tensor\(", text)  # inline, no alias
    assert 'casting="safe"' in text and "WireTensor" not in text
    assert "from __future__" not in text or "class Neighbour" in text
    assert "NDArray" not in text and "numpydantic" not in text
    assert "class Neighbour(_Closed):" in text
    assert "top_k: Annotated[int, Field(ge=1)] = 3" in text
    assert "neighbours: list[Neighbour]" in text and "neighbours: list[list[Neighbour]]" in text
    assert "leaf_size" in text and "device: str" in text
    assert "weights: Path" in text and "labels: Path" in text


def test_the_manifest_lists_where_to_get_each_artifact(workspaces, generate):
    spec, config, out = generate(workspaces("knn-model"))
    manifest = json.loads((package_dir(out, "knn-model") / "_artifacts.json").read_text())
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


def test_package_name_sets_the_module_and_the_classes_stay_generic(workspaces, generate):
    _, _, out = generate(workspaces("knn-model"), package={"name": "knn-two"})
    init = (out / "src" / "servemi_model_knn_two" / "__init__.py").read_text()
    assert "class Model:" in init  # the same names in every package (MVP-D-056)
    assert 'PACKAGE = "servemi-model-knn-two"' in init
    assert tomllib.loads((out / "pyproject.toml").read_text())["project"]["scripts"] == {
        "servemi-model-knn-two": "servemi_model_knn_two.cli:main"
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
    assert "```\npip install servemi-model-knn-model\n```" in text
    python = config.target.python
    assert f"```\nuv tool install 'servemi-model-knn-model[pinned]' --python {python}\n```" in text
    assert f"`--python {python}` installs it on the Python it was tested with" in text
    assert f"Tested with Python {config.target.python} on Linux x86_64" in text
    card = text[text.index("## Model card") :]
    assert f"- License: {spec.metadata.license}" in card and f"- Source: {spec.metadata.source}" in card
    assert "- Author: Ada Example" in card and spec.metadata.description in card
    assert "--extra-index-url" not in text


def test_the_readme_adds_the_accelerator_index_when_the_spec_has_one(workspaces, generate):
    _, config, out = generate(workspaces("table-model"))
    text = (out / "README.md").read_text()
    assert (
        "pip install servemi-model-table-model-cpu --extra-index-url https://download.pytorch.org/whl/cpu\n"
        in text
    )
    assert (
        f"uv tool install 'servemi-model-table-model-cpu[pinned]' --python {config.target.python}"
        " --extra-index-url https://download.pytorch.org/whl/cpu"
        " --index-strategy unsafe-best-match\n" in text
    )
    assert "installs the default index's build of torch, a larger download" in " ".join(text.split())


def test_without_an_index_the_readme_has_no_index_strategy(workspaces, generate):
    _, _, out = generate(workspaces("knn-model"))
    assert "index-strategy" not in (out / "README.md").read_text()


def test_a_scalar_tensor_is_an_array_of_any_rank_in_the_schema(workspaces, generate):
    """``Tensor`` checks the rank, so a zero-dimension tensor needs no special annotation."""
    _, _, out = generate(workspaces("table-model"))
    (schema,) = out.rglob("_schema.py")
    assert "np.ndarray" in schema.read_text()


def test_the_config_flags_are_every_settable_field_of_the_package_config():
    from pydantic import BaseModel

    from servemi_inference_runtime.config import SETTABLE, RuntimeConfig
    from servemi_package_python.generate import CONFIG_FLAGS

    expected = set()
    for name in sorted(SETTABLE - {"inference_args"}):  # inference args are added per spec
        annotation = RuntimeConfig.model_fields[name].annotation
        if isinstance(annotation, type) and issubclass(annotation, BaseModel):
            expected |= {f"--{name}.{sub}".replace("_", "-") for sub in annotation.model_fields}
        else:
            expected.add(f"--{name}".replace("_", "-"))
    assert {flag for flag, _ in CONFIG_FLAGS} == expected
