"""Rewriting the user's imports (MVP-D-017, MVP-V-009)."""

from __future__ import annotations

import ast

import pytest

from servemi_package_python.rewrite import rewrite_imports, top_level_names

OWN = {"knn"}


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("from knn.util import f\n", "from m._model.knn.util import f\n"),
        ("from knn import util\n", "from m._model.knn import util\n"),
        ("import knn\n", "from m._model import knn\n"),
        ("import knn as k\n", "from m._model import knn as k\n"),
        ("import knn.util as u\n", "from m._model.knn import util as u\n"),
        ("import knn.util\n", "import m._model.knn.util; from m._model import knn\n"),
        ("import os, knn.model as m2\n", "import os; from m._model.knn import model as m2\n"),
        ("import os\nimport numpy as np\n", "import os\nimport numpy as np\n"),
        ("from . import x\nfrom .knn import y\n", "from . import x\nfrom .knn import y\n"),
        ("from numpy import knn\n", "from numpy import knn\n"),
        ("from knn import (a,\n    b)\n", "from m._model.knn import (a,\n    b)\n"),
        ("if x:\n    from knn.a import b  # note\n", "if x:\n    from m._model.knn.a import b  # note\n"),
        ('importlib.import_module("knn.x")\n', 'importlib.import_module("knn.x")\n'),
        ("import knn.util \\\n    as u\n", "from m._model.knn import util as u\n\n"),
        ('s = "from knn import x"\n', 's = "from knn import x"\n'),
    ],
)
def test_rewrites(source, expected):
    assert rewrite_imports(source, "m", OWN) == expected


def test_line_numbers_stay_the_same():
    source = "import os\nimport knn.util\nfrom knn import a, \\\n    b\nx = 1\nimport knn.util as u, \\\n    os\ny = 2\n"
    result = rewrite_imports(source, "m", OWN)
    assert result.count("\n") == source.count("\n")
    ast.parse(result)
    assert result.splitlines()[4] == "x = 1" and result.splitlines()[7] == "y = 2"


def test_non_ascii_text_before_an_import_keeps_the_offsets():
    source = 'x = "é→ü"; y = 1\nfrom knn.util import f  # é\n'
    assert rewrite_imports(source, "m", OWN) == 'x = "é→ü"; y = 1\nfrom m._model.knn.util import f  # é\n'


def test_rewriting_is_stable_when_applied_twice_to_other_names():
    once = rewrite_imports("from knn.util import f\n", "m", OWN)
    assert rewrite_imports(once, "m", OWN) == once


def test_a_syntax_error_is_left_for_the_user():
    assert rewrite_imports("def (:\n", "m", OWN) == "def (:\n"


def test_top_level_names(tmp_path):
    (tmp_path / "knn").mkdir()
    (tmp_path / "knn" / "model.py").write_text("")
    (tmp_path / "helpers.py").write_text("")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "x.txt").write_text("")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "_servemi_steps.py").write_text("")
    assert top_level_names(tmp_path) == {"knn", "helpers", "_servemi_steps"}
