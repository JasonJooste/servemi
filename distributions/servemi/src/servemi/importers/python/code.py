"""Copying the user's code into the workspace (R-FUNC-IMP-003, vision D-029): ``*.py`` and
``py.typed`` files only, recursively, keeping the layout."""

from __future__ import annotations

import logging
import os
import shutil
from collections.abc import Collection
from pathlib import Path

log = logging.getLogger("servemi")

__all__ = ["copy_code"]

CODE_FILES = ("py.typed",)


def skip_directory(path: Path, skipped: Collection[Path]) -> bool:
    """Directories that aren't the model's code: hidden ones, caches, virtual environments and the
    spec and package workspaces (which may sit inside the model's directory)."""
    return (
        path.name.startswith(".")
        or path.name == "__pycache__"
        or (path / "pyvenv.cfg").exists()
        or path.resolve() in skipped
    )


def copy_code(
    root: Path, code: Path, *, skip: Collection[Path], declared: Collection[str], reserved: str
) -> list[str]:
    """Copy the Python files of ``root`` into ``code``; warn for every other file that isn't
    declared as a bundled artifact or an example file. Returns the relative paths copied."""
    copied: list[str] = []
    skipped = {path.resolve() for path in skip}
    code.mkdir(parents=True, exist_ok=True)
    for directory, subdirs, files in os.walk(root):
        here = Path(directory)
        subdirs[:] = sorted(d for d in subdirs if not skip_directory(here / d, skipped))
        for name in sorted(files):
            path = here / name
            relative = path.relative_to(root).as_posix()
            if name.endswith(".py") or name in CODE_FILES:
                if relative == reserved:
                    raise ValueError(f"{relative}: the code directory has a file named like the steps module")
                target = code / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
                copied.append(relative)
            elif relative not in declared and not name.startswith("."):
                log.warning(
                    f"skipped {relative}: only *.py and py.typed files are copied into code/; "
                    "declare the file as a bundled artifact or an example file if the model needs it"
                )
    return copied
