"""Every file copied into generated packages carries the MIT-0 header (R-COMP-001)."""

from __future__ import annotations

import importlib.util
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "check_spdx.py"


def load_script():
    spec = importlib.util.spec_from_file_location("check_spdx", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_copied_file_has_the_header():
    module = load_script()
    files = module.copied_files()
    assert len(files) > 10
    assert [p for p in files if module.missing_header(p)] == []


def test_a_file_without_the_header_is_found():
    module = load_script()
    with tempfile.TemporaryDirectory() as tmp:
        bad = Path(tmp) / "x.py"
        bad.write_text('"""no header"""\n')
        good = Path(tmp) / "y.py"
        good.write_text("# SPDX-License-Identifier: MIT-0\n")
        assert module.missing_header(bad) and not module.missing_header(good)
