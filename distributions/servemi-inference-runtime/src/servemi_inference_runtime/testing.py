"""The package's own ``test``: run every example of the spec and compare (R-FUNC-INF-009).

``test`` prints ``PASS <name>`` or ``FAIL <name>`` per example, with the expected and actual values
and the observed output schema (as a ``# suggested`` snippet) under a failing one.
"""

import json
import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import codec_json
from .wire import WireError, dumps, loads

__all__ = ["ExampleResult", "TestReport", "compare", "load_examples", "run_examples"]

__test__ = False  # not a pytest test, whatever collects this module


@dataclass
class ExampleResult:
    name: str
    passed: bool
    message: str = ""


@dataclass
class TestReport:
    __test__ = False

    results: list[ExampleResult] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(result.passed for result in self.results)


def _read_file(path: Path, row: bool = False) -> Any:
    """A file's value in the wire form; with ``row``, a table file's one row, as one row object
    (a batched model's table input or output, whose item is a row, MVP-D-069)."""
    suffix = path.suffix.lower()
    if row:
        rows = _read_file(path)
        if not isinstance(rows, list) or len(rows) != 1:
            count = len(rows) if isinstance(rows, list) else "no"
            raise ValueError(
                f"{path.name}: holds {count} rows; an example of a batched model is one item, "
                "so its table file holds one row"
            )
        return rows[0]
    if suffix == ".npy":
        import numpy as np

        array = np.load(path, allow_pickle=False)
        return codec_json.tensor_to_json(array)
    if suffix == ".json":
        return loads(path.read_text(encoding="utf-8"))
    if suffix == ".csv":
        import pandas as pd

        return json.loads(pd.read_csv(path).to_json(orient="records", date_format="iso"))
    if suffix == ".parquet":
        import pandas as pd

        return json.loads(pd.read_parquet(path).to_json(orient="records", date_format="iso"))
    if suffix == ".safetensors":
        from safetensors.numpy import load_file

        tensors = load_file(str(path))
        array = next(iter(tensors.values()))
        return codec_json.tensor_to_json(array)
    raise ValueError(f"{path.name}: unsupported example file type")


def _resolve(value: Any, base: Path) -> Any:
    if isinstance(value, Mapping) and "file" in value and set(value) <= {"file", "sha256", "row"}:
        return _read_file(base / value["file"], row=bool(value.get("row")))
    return value


def load_examples(package_dir: Path) -> list[dict[str, Any]]:
    """The examples as written; ``resolve_example`` reads the files one refers to."""
    return json.loads((package_dir / "_examples" / "examples.json").read_text(encoding="utf-8"))


def resolve_example(example: dict[str, Any], package_dir: Path) -> None:
    """Replace the file references of one example by their contents, in place."""
    base = package_dir / "_examples"
    request = example["request"]
    request["inputs"] = {k: _resolve(v, base) for k, v in request["inputs"].items()}
    if example.get("response"):
        example["response"]["outputs"] = {
            k: _resolve(v, base) for k, v in example["response"]["outputs"].items()
        }


# -- comparing ----------------------------------------------------------------------------------


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str) and value in ("NaN", "Infinity", "-Infinity"):
        return float(value.replace("Infinity", "inf"))
    return None


def compare(expected: Any, actual: Any, atol: float, rtol: float, where: str = "") -> list[str]:
    """The differences between two JSON values; numbers may differ by ``atol + rtol * |expected|``."""
    here = where or "outputs"
    if isinstance(expected, Mapping) and isinstance(actual, Mapping):
        out: list[str] = []
        for key in expected:
            if key not in actual:
                out.append(f"{here}.{key}: missing")
            else:
                out.extend(compare(expected[key], actual[key], atol, rtol, f"{here}.{key}"))
        out.extend(f"{here}.{key}: unexpected" for key in actual if key not in expected)
        return out
    if isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            return [f"{here}: expected {len(expected)} items, got {len(actual)}"]
        return [
            d
            for i, (e, a) in enumerate(zip(expected, actual, strict=True))
            for d in compare(e, a, atol, rtol, f"{here}[{i}]")
        ]
    e, a = _number(expected), _number(actual)
    if e is not None and a is not None:
        if math.isnan(e) and math.isnan(a):
            return []
        if e == a or abs(e - a) <= atol + rtol * abs(e):
            return []
        return [f"{here}: expected {expected}, got {actual}"]
    return [] if expected == actual else [f"{here}: expected {expected!r}, got {actual!r}"]


def _observed_schema(outputs: Mapping[str, Any]) -> list[str]:
    """The observed output fields as a ``# suggested`` YAML snippet."""
    lines = ["  # suggested: the outputs as observed", "  # io:", "  #   outputs:"]
    for name, value in outputs.items():
        lines.append(f"  #     {name}:")
        if isinstance(value, Mapping) and set(value) == {"type", "dtype", "shape", "value"}:
            lines += [
                "  #       kind: tensor",
                f"  #       dtype: {value['dtype']}",
                f"  #       shape: {value['shape']}",
            ]
        elif isinstance(value, (list, Mapping)) and _is_rows(value):
            row = value[0] if isinstance(value, list) else value
            lines.append("  #       kind: table")
            lines.append(f"  #       columns: {list(row)}")
        else:
            lines.append("  #       kind: python")
    return lines


def _is_rows(value: Any) -> bool:
    row = value[0] if isinstance(value, list) and value else value
    return (
        isinstance(row, Mapping) and bool(row) and all(not isinstance(v, (dict, list)) for v in row.values())
    )


# -- running -----------------------------------------------------------------------------------


def run_examples(
    model: Any, answer: Callable[..., bytes], package_dir: Path, *, echo: bool = False, out: Any = None
) -> TestReport:
    """Run every example of ``_examples/examples.json`` through ``answer(model, body, batch=False)``
    and compare the outputs; print ``PASS``/``FAIL`` lines when ``echo``."""
    report = TestReport()
    for example in load_examples(package_dir):
        name = example["name"]
        problems: list[str] = []
        observed: dict[str, Any] = {}
        try:
            resolve_example(example, package_dir)
            request = example["request"]
            body = dumps({"inputs": request["inputs"], "parameters": request["parameters"]})
            observed = loads(answer(model, body, batch=False))["outputs"]
        except WireError as error:
            problems.append(f"{error.code}: {error.message}")
            observed = {}
        except (ImportError, OSError, ValueError) as error:
            problems.append(f"example file: {type(error).__name__}: {error}")
        if not problems and example.get("response"):
            tolerance = example["tolerance"]
            problems = compare(
                example["response"]["outputs"], observed, float(tolerance["atol"]), float(tolerance["rtol"])
            )
        result = ExampleResult(name, not problems, "; ".join(problems))
        report.results.append(result)
        if echo:
            print(f"{'PASS' if result.passed else 'FAIL'} {name}", file=out)
            if not result.passed:
                for problem in problems:
                    print(f"  {problem}", file=out)
                if example.get("response"):
                    print(f"  expected: {dumps(example['response']['outputs'])}", file=out)
                print(f"  actual: {dumps(observed)}", file=out)
                for line in _observed_schema(observed):
                    print(line, file=out)
    return report
