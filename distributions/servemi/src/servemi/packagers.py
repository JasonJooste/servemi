"""ServeMI's packagers and how ``servemi`` finds them (vision D-004)."""

from __future__ import annotations

from importlib import import_module
from importlib.util import find_spec

from servemi.errors import ServemiError

__all__ = ["PACKAGERS", "load_packager"]

#: name -> (distribution, module that holds ``PACKAGER``); ``servemi`` finds packagers by this table.
PACKAGERS: dict[str, tuple[str, str]] = {
    "python": ("servemi-package-python", "servemi_package_python"),
    "deb": ("servemi-package-deb", "servemi_package_deb"),
    "rest": ("servemi-package-rest", "servemi_package_rest"),
}


def load_packager(name: str):  # noqa: ANN201
    if name not in PACKAGERS:
        raise ServemiError(f"no packager '{name}'; available: {', '.join(PACKAGERS)}")
    distribution, module = PACKAGERS[name]
    if find_spec(module) is None:
        raise ServemiError(
            f"no packager '{name}' installed; install {distribution} "
            f"(`uv tool install servemi-cli --with {distribution}`, or `pip install {distribution}`)"
        )
    packager = getattr(import_module(module), "PACKAGER", None)
    if packager is None:
        raise ServemiError(f"packager '{name}' ({distribution}) has no PACKAGER")
    return packager()
