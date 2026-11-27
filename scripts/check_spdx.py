#!/usr/bin/env python3
# SPDX-License-Identifier: MIT-0
"""Fail when a file that is copied into generated packages lacks an MIT-0 header (R-COMP-001).

The copied files are the modules under ``_runtime/`` and the Jinja templates (``*.j2``) of every
distribution. Run from anywhere; exits 1 and lists the offenders.
"""

from __future__ import annotations

import sys
from pathlib import Path

HEADER = "SPDX-License-Identifier: MIT-0"
ROOT = Path(__file__).resolve().parent.parent


def copied_files(root: Path = ROOT) -> list[Path]:
    runtime = [p for p in root.glob("distributions/*/src/*/_runtime/*.py")]
    templates = [p for p in root.glob("distributions/*/src/*/templates/**/*.j2")]
    return sorted(runtime + templates)


def missing_header(path: Path) -> bool:
    head = path.read_text(encoding="utf-8").splitlines()[:3]
    return not any(HEADER in line for line in head)


def main() -> int:
    bad = [p for p in copied_files() if missing_header(p)]
    for path in bad:
        print(f"{path.relative_to(ROOT)}: missing '{HEADER}' in its first lines", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
