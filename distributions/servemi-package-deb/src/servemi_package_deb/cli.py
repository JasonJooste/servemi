"""The ``servemi-package-deb`` command: ``servemi package deb`` under its own name (MVP-D-060)."""

from __future__ import annotations


def main() -> int:
    from servemi.cli import run_tool

    return run_tool("servemi-package-deb", "package", "deb")
