"""Checks the code blocks of the user documentation with Sybil (R-MAINT-003, MVP-D-038).

``python`` blocks run, ``console`` blocks run their ``$`` commands in a scratch directory and compare
the output (``...`` matches anything), ``{.yaml .spec}`` blocks are validated as specs, and the
``{.json .wire-…}`` blocks are validated against the JSON Schema ServeMI exports for the page's last
spec. ``<!-- invisible-code-block: python -->`` blocks are the hidden setup.

Run it from the repository root: ``python -m pytest docs/guide``. It needs ``uv`` and the network (the
getting-started page packages a model).
"""

from __future__ import annotations

import doctest
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

import jsonschema
import pytest
from sybil import Sybil
from sybil.parsers.abstract import AbstractCodeBlockParser
from sybil.parsers.markdown import PythonCodeBlockParser, SkipParser
from sybil.parsers.markdown.lexers import FencedCodeBlockLexer

from servemi_spec import export_json_schema, validate_spec_data
from servemi_spec._runtime.yamlconf import load_yaml, to_plain

MODEL = '''\
from pydantic import BaseModel


class Reply(BaseModel):
    echo: str


class Params(BaseModel):
    top_k: int = 1


class Knn:
    def predict(self, text: str, parameters: Params) -> Reply:
        return Reply(echo=text.upper() * parameters.top_k)
'''

CONFIG = """\
metadata:
  name: knn-model
  version: 1.0.0
  description: Shouts the text it is given.
  authors: [{name: Ada}]
  license: MIT
  source: https://example.org/knn
environment:
  python: ">=3.11"
  dependencies: []
artifacts: {}
examples:
  - request: {inputs: {text: hi}, parameters: {}}
    response: {outputs: {echo: HI}}
"""

CHECKER = doctest.OutputChecker()
FLAGS = doctest.ELLIPSIS | doctest.NORMALIZE_WHITESPACE


class Scratch:
    """A scratch working directory with the model of the examples and ServeMI's own directories."""

    def __init__(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="servemi-docs-")
        self.root = Path(self.tmp.name) / "work"
        (self.root / "knn").mkdir(parents=True)
        (self.root / "knn" / "knn.py").write_text(MODEL, encoding="utf-8")
        (self.root / "knn.yaml").write_text(CONFIG, encoding="utf-8")
        home = Path(self.tmp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("SERVEMI__", "XDG_"))}
        self.env.update(
            HOME=str(home / "home"),
            XDG_CACHE_HOME=str(home / "cache"),
            XDG_CONFIG_HOME=str(home / "config"),
            XDG_DATA_HOME=str(home / "data"),
        )
        self.env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + self.env.get("PATH", "")

    def run(self, command: str) -> tuple[int, str]:
        words = shlex.split(command)
        if words[0] == "servemi":
            words = [sys.executable, "-m", "servemi", *words[1:]]
        elif words[0] == "servemi-archive":
            words = [sys.executable, "-m", "servemi_archive", *words[1:]]
        done = subprocess.run(
            words,
            cwd=self.root,
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
            timeout=900,
        )
        return done.returncode, done.stdout


def setup(namespace: dict) -> None:
    namespace["scratch"] = Scratch()
    namespace["root"] = namespace["scratch"].root


def teardown(namespace: dict) -> None:
    namespace["scratch"].tmp.cleanup()


def console(example) -> None:
    """``$ command`` lines run in turn; the lines after one are its expected output."""
    scratch: Scratch = example.namespace["scratch"]
    blocks: list[tuple[str, list[str]]] = []
    for line in example.parsed.splitlines():
        if line.startswith("$ "):
            blocks.append((line[2:], []))
        elif blocks:
            blocks[-1][1].append(line)
    assert blocks, "a console block needs a `$ command` line"
    for command, expected in blocks:
        _, output = scratch.run(command)
        want = "\n".join(expected).strip()
        if want and not CHECKER.check_output(want + "\n", output.strip() + "\n", FLAGS):
            raise AssertionError(
                f"$ {command}\nexpected:\n{want}\ngot:\n{output.strip()}\n"
                + CHECKER.output_difference(doctest.Example(command, want + "\n"), output + "\n", FLAGS)
            )


def spec_block(example) -> None:
    data = to_plain(load_yaml(example.parsed))
    example.namespace["spec"] = validate_spec_data(data)


def wire_block(form: str, side: str):
    def evaluate(example) -> None:
        spec = example.namespace.get("spec")
        assert spec is not None, "a wire example comes after the `{.yaml .spec}` block it is for"
        schema = export_json_schema(spec, form=form)[side]
        jsonschema.validate(json.loads(example.parsed), schema)

    return evaluate


def shown_file(path: str):
    """A block that shows a file of the examples' scratch directory: it must be that file."""

    def evaluate(example) -> None:
        shown = example.parsed
        actual = (example.namespace["root"] / path).read_text(encoding="utf-8")
        assert shown.strip() == actual.strip(), f"the page shows {path} differently from the examples' copy"

    return evaluate


def error_block(example) -> None:
    document = json.loads(example.parsed)["error"]
    assert document["code"] in {"invalid_input", "model_error", "environment_error", "internal_error"}
    assert isinstance(document["message"], str) and isinstance(document["errors"], list)


class Block(AbstractCodeBlockParser):
    """A fenced block whose whole info string is ``language`` (``{.yaml .spec}``, which MkDocs reads as a language and a class)."""

    def __init__(self, language: str, evaluator) -> None:
        lexer = FencedCodeBlockLexer(
            language=re.escape(language), mapping={"language": "arguments", "source": "source"}
        )
        super().__init__([lexer], language, evaluator)


pytest_collect_file = Sybil(
    parsers=[
        SkipParser(),
        PythonCodeBlockParser(),
        Block("console", console),
        Block('python title="knn/knn.py"', shown_file("knn/knn.py")),
        Block('yaml title="knn.yaml"', shown_file("knn.yaml")),
        Block("{.yaml .spec}", spec_block),
        Block("{.json .wire-request}", wire_block("single", "request")),
        Block("{.json .wire-response}", wire_block("single", "response")),
        Block("{.json .wire-batch-request}", wire_block("batch", "request")),
        Block("{.json .wire-batch-response}", wire_block("batch", "response")),
        Block("{.json .wire-error}", error_block),
    ],
    patterns=["*.md"],
    setup=setup,
    teardown=teardown,
).pytest()


@pytest.fixture(scope="session", autouse=True)
def _needs_uv():
    if subprocess.run(["uv", "--version"], capture_output=True, check=False).returncode != 0:
        pytest.skip("uv is needed to run the documentation's examples")
