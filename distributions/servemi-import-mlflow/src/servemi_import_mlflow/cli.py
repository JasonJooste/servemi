"""The ``servemi-import-mlflow`` command: ``servemi import mlflow`` under its own name (MVP-D-060)."""

from __future__ import annotations


def main() -> int:
    from servemi.cli import run_tool

    return run_tool("servemi-import-mlflow", "import", "mlflow")
