"""The files a spec points at in the model's directory: bundled artifacts and example files.

Both are looked up under the model directory at the path the spec gives (a bundled artifact's
``path``, an example's ``file``), checksummed here and copied into the workspace (``bundled/<path>``,
``examples/…``). A level may leave ``sha256`` (and a bundled artifact's ``size``) out: they are facts
about the file, so import reads them; a value that disagrees with the file fails (MVP-D-030).
"""

from __future__ import annotations

import shutil
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from servemi_spec import sha256_file
from servemi_spec.models import BUNDLED_FILE_MAX, BUNDLED_TOTAL_MAX, relative_posix_path
from servemi_spec.workspace import BUNDLED_HINT

__all__ = ["FileCopy", "copy_files", "resolve_files"]


@dataclass(frozen=True)
class FileCopy:
    source: Path
    destination: str  # relative to the workspace
    # an example file the spec records at its workspace path (`examples/<name>`), because it came from
    # beside a config or from an absolute path: a failed run keeps it too (MVP-D-052)
    carried: bool = False


def _resolve(
    root: Path, where: str, relative: Any, errors: list[str], extra_roots: Sequence[Path] = ()
) -> Path | None:
    if not isinstance(relative, str):
        return None  # the spec's own validation reports the type
    if relative.startswith("/") and extra_roots:  # an absolute path: only from a directory import owns
        path = Path(relative).resolve()
        if not any(path.is_relative_to(r.resolve()) for r in extra_roots):
            errors.append(
                f"{where}: {relative} is outside the model directory and the specs directory "
                "(an example file is a relative path in the model directory, or a file import wrote)"
            )
            return None
        if not path.is_file():
            errors.append(f"{where}: {relative} is not a file")
            return None
        return path
    try:
        relative_posix_path(relative)
    except ValueError as error:
        errors.append(f"{where}: {error}")
        return None
    path = root / relative
    if not path.is_file():
        errors.append(f"{where}: {relative} is not a file in {root}")
        return None
    return path


def _fill(node: dict[str, Any], key: str, value: Any, where: str, shown: str, errors: list[str]) -> None:
    if key not in node:
        node[key] = value
    elif node[key] != value:
        errors.append(f"{where}.{key}: {node[key]!r} doesn't match {shown} ({value!r})")


def _example_path(
    root: Path, config_dirs: Sequence[Path], where: str, relative: str, errors: list[str]
) -> tuple[Path | None, bool]:
    """A relative example file: in a config file's directory (the last config first), else the model's.

    Returns the path and whether it came from a config's directory (MVP-D-051).
    """
    try:
        relative_posix_path(relative)
    except ValueError as error:
        errors.append(f"{where}: {error}")
        return None, False
    for directory in (*reversed(config_dirs), root):
        if (directory / relative).is_file():
            return directory / relative, directory != root
    searched = ", ".join(str(d) for d in (*reversed(config_dirs), root))
    errors.append(f"{where}: {relative} is not a file in {searched}")
    return None, False


def resolve_files(
    data: dict[str, Any], root: Path, extra_roots: Sequence[Path] = (), config_dirs: Sequence[Path] = ()
) -> tuple[list[FileCopy], list[str]]:
    """Check and complete the file entries of the merged spec data, in place.

    A relative example file is looked up in the directory of each config file given (``config_dirs``,
    the last config first) and then in the model directory; a bundled artifact's path only in the model
    directory.
    """
    copies: list[FileCopy] = []
    errors: list[str] = []
    total = 0

    artifacts = data.get("artifacts")
    for name, artifact in artifacts.items() if isinstance(artifacts, dict) else []:
        if not (isinstance(artifact, dict) and artifact.get("source") == "bundled"):
            continue
        where = f"artifacts.{name}"
        path = _resolve(root, f"{where}.path", artifact.get("path"), errors)
        if path is None:
            continue
        shown = f"the file {artifact['path']}"
        _fill(artifact, "sha256", sha256_file(path), where, shown, errors)
        _fill(artifact, "size", path.stat().st_size, where, shown, errors)
        total += path.stat().st_size
        copies.append(FileCopy(path, f"bundled/{artifact['path']}"))

    examples = data.get("examples")
    for number, example in enumerate(examples if isinstance(examples, list) else []):
        for section, key in (("request", "inputs"), ("response", "outputs")):
            values = (example.get(section) or {}).get(key) if isinstance(example, dict) else None
            if not isinstance(values, dict) or not isinstance(example.get(section), dict):
                continue
            for name, value in values.items():
                if not (isinstance(value, dict) and "file" in value and set(value) <= {"file", "sha256"}):
                    continue
                where = f"examples[{number}].{section}.{key}.{name}"
                from_config = False
                if isinstance(value["file"], str) and not value["file"].startswith("/"):
                    path, from_config = _example_path(
                        root, config_dirs, where + ".file", value["file"], errors
                    )
                else:
                    path = _resolve(root, f"{where}.file", value["file"], errors, extra_roots)
                if path is None:
                    continue
                carried = from_config or value["file"].startswith("/")
                if carried:  # copied under its name: the spec records that
                    destination = f"examples/{path.name}"
                    if any(c.destination == destination and c.source != path for c in copies):
                        errors.append(f"{where}.file: another example file is already named {path.name}")
                        continue
                    value["file"] = destination
                size = path.stat().st_size
                if size > BUNDLED_FILE_MAX:
                    errors.append(
                        f"{where}.file: {value['file']} is {size} bytes "
                        f"(expected at most {BUNDLED_FILE_MAX // 2**20} MiB); {BUNDLED_HINT}"
                    )
                    continue
                _fill(value, "sha256", sha256_file(path), where, f"the file {value['file']}", errors)
                total += size
                copies.append(FileCopy(path, value["file"], carried))
    if total > BUNDLED_TOTAL_MAX:
        errors.append(
            f"artifacts: bundled and example files total {total} bytes "
            f"(expected at most {BUNDLED_TOTAL_MAX // 2**20} MiB in all); {BUNDLED_HINT}"
        )
    return copies, errors


def copy_files(copies: list[FileCopy], workspace: Path) -> None:
    for item in copies:
        target = workspace / item.destination
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(item.source, target)
