"""ServeMI's importers and how ``servemi`` finds them (vision D-006)."""

from __future__ import annotations

from importlib import import_module
from importlib.util import find_spec

from servemi.errors import ServemiError

__all__ = ["IMPORTERS", "load_importer"]

#: name -> (distribution, module that holds ``Importer``); ``servemi`` finds importers by this table.
IMPORTERS: dict[str, tuple[str, str]] = {
    "python": ("servemi-cli", "servemi.importers.python"),
    "mlflow": ("servemi-import-mlflow", "servemi_import_mlflow"),
}


def load_importer(name: str):  # noqa: ANN201
    if name not in IMPORTERS:
        raise ServemiError(f"no importer '{name}'; available: {', '.join(IMPORTERS)}")
    distribution, module = IMPORTERS[name]
    if find_spec(module) is None:
        raise ServemiError(
            f"no importer '{name}' installed; install {distribution} "
            f"(`uv tool install servemi-cli --with {distribution}`, or `pip install {distribution}`)"
        )
    importer = getattr(import_module(module), "IMPORTER", None)
    if importer is None:
        raise ServemiError(f"importer '{name}' ({distribution}) has no IMPORTER")
    return importer()
