"""What a virtual environment says about the model's environment (MVP-D-046).

Read from its files, never run: the Python version from ``pyvenv.cfg`` and the installed
distributions from ``*.dist-info``. The suggestions are the interpreter's minor version and the
installed distributions that provide a module the model's code imports, pinned to their versions
(local versions such as ``+cpu`` left off). What those distributions need in turn is the installer's
business, so it isn't listed.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterable
from dataclasses import dataclass
from email.parser import Parser
from pathlib import Path

__all__ = ["VenvFacts", "imported_modules", "read_venv"]

_PYTHON = re.compile(r"^(\d+)\.(\d+)")


@dataclass(frozen=True)
class VenvFacts:
    python: str | None  # a PEP 440 range for the interpreter's minor version
    dependencies: list[str]


def _normal(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def imported_modules(files: Iterable[Path]) -> set[str]:
    """The top-level names the Python ``files`` import (``import a.b`` gives ``a``); a file that
    doesn't parse is left out."""
    names: set[str] = set()
    for file in files:
        try:
            tree = ast.parse(file.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names.add(node.module.split(".")[0])
    return names


def _modules(info: Path) -> set[str]:
    """The top-level modules one ``*.dist-info`` directory installs."""
    top = info / "top_level.txt"
    if top.is_file():
        return {
            line.strip()
            for line in top.read_text(encoding="utf-8", errors="replace").splitlines()
            if line.strip()
        }
    record = info / "RECORD"
    found: set[str] = set()
    if record.is_file():
        for line in record.read_text(encoding="utf-8", errors="replace").splitlines():
            first = line.split(",")[0].split("/")[0]
            if first and not first.endswith((".dist-info", ".data", ".pth")) and first != "..":
                found.add(first.removesuffix(".py"))
    return found


def read_venv(path: Path, imports: set[str]) -> VenvFacts:
    """Raises ``ValueError`` (with the reason) when ``path`` isn't a virtual environment."""
    config = path / "pyvenv.cfg"
    if not path.is_dir() or not config.is_file():
        raise ValueError(f"{path} is not a virtual environment (it has no pyvenv.cfg)")
    version = None
    for line in config.read_text(encoding="utf-8", errors="replace").splitlines():
        key, _, value = line.partition("=")
        if key.strip() in ("version", "version_info") and _PYTHON.match(value.strip()):
            version = value.strip()
            break
    python = None
    if version and (found := _PYTHON.match(version)):
        major, minor = int(found.group(1)), int(found.group(2))
        python = f">={major}.{minor},<{major}.{minor + 1}"
    dependencies: dict[str, str] = {}
    for site in [*path.glob("lib/python*/site-packages"), *path.glob("Lib/site-packages")]:
        for metadata in sorted(site.glob("*.dist-info/METADATA")):
            message = Parser().parsestr(
                metadata.read_text(encoding="utf-8", errors="replace"), headersonly=True
            )
            name, release = message.get("Name"), message.get("Version")
            if name and release and _modules(metadata.parent) & imports:
                dependencies[_normal(name)] = f"{name}=={release.split('+')[0]}"
    return VenvFacts(python, [dependencies[key] for key in sorted(dependencies)])
