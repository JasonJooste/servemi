"""Throwaway generator for the codegen POC: spec.yaml + model_code/ -> a Python package.

    generate.py <out-dir>

Everything that is computed is computed here; the templates only loop and substitute.
"""

import shutil
import sys
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined

HERE = Path(__file__).parent
DTYPES = {"float32": "np.float32", "float64": "np.float64", "int64": "np.int64", "bool": "np.bool_"}
JSON_TYPES = {"number": "float", "integer": "int", "string": "str", "boolean": "bool"}


def pascal(name: str) -> str:
    return "".join(part.capitalize() for part in name.split("-"))


def describe(fields: dict) -> list[dict]:
    """One entry per field with its Python annotation, computed here, not in the template."""
    out = []
    for name, field in fields.items():
        if field.get("kind") == "tensor":
            shape = ", ".join(str(n) for n in field["shape"])
            annotation = f'NDArray[Shape["{shape}"], {DTYPES[field["dtype"]]}]'
            wire = "tensor"
        else:
            annotation = JSON_TYPES[field["type"]]
            wire = "python"
        default = field.get("default")
        out.append(
            {
                "name": name,
                "annotation": annotation,
                "wire": wire,
                "default": repr(default) if default is not None else None,
                "dtype": field.get("dtype"),
                "description": field.get("description", "(no description)"),
            }
        )
    return out


def main(out: Path) -> None:
    spec = yaml.safe_load((HERE / "spec.yaml").read_text())
    module = spec["name"].replace("-", "_")
    module_name, class_name = spec["entry"].split(":")
    env = Environment(
        loader=FileSystemLoader(HERE / "templates"),
        undefined=StrictUndefined,
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    context = {
        "name": spec["name"],
        "module": module,
        "wrapper": pascal(spec["name"]),
        "version": spec["version"],
        "description": spec["description"],
        "inputs": describe(spec["io"]["inputs"]),
        "parameters": describe(spec["io"]["parameters"]),
        "outputs": describe(spec["io"]["outputs"]),
        "model_module": module_name,
        "model_class": class_name,
        "examples": spec["examples"],
    }
    package = out / "src" / module
    (package / "_model").mkdir(parents=True)
    for template, target in {
        "pyproject.toml.j2": out / "pyproject.toml",
        "__init__.py.j2": package / "__init__.py",
        "_schema.py.j2": package / "_schema.py",
        "_wrapper.py.j2": package / "_wrapper.py",
        "_cli.py.j2": package / "_cli.py",
    }.items():
        target.write_text(env.get_template(template).render(**context))
    # The user's code is copied untouched. (The real generator rewrites its imports, MVP-D-017.)
    for source in (HERE / "model_code").glob("*.py"):
        shutil.copy(source, package / "_model" / source.name)
    (package / "_model" / "__init__.py").touch()
    (package / "_examples.json").write_text(
        __import__("json").dumps(spec["examples"], indent=2) + "\n"
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
