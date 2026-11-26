# SPDX-License-Identifier: MIT-0
"""The four configuration scopes and what belongs to each (R-FUNC-CFG-003, MVP-V-006).

Every document or settings class rejects a field of another scope, and says which scope the field
belongs to and where to set it. The table is shared by ServeMI and the generated packages, which
have to say the same thing, so it is a runtime file: standard library only.
"""

from __future__ import annotations

__all__ = ["SCOPE_TOP_LEVEL", "SCOPES", "explain_unknown", "scopes_of"]

SCOPES = {
    "spec": ("a spec field", "with a --config file, SERVEMI__SPEC__<FIELD> or a flag"),
    "package": (
        "a package config field",
        "with a --package-config file, SERVEMI__PACKAGE__<FIELD> or a flag",
    ),
    "runtime": (
        "a runtime setting of a generated package",
        "in the package's config.yaml, with <PREFIX>__<SETTING> or a flag of the package's CLI",
    ),
    "servemi": (
        "a ServeMI setting",
        "in ~/.config/servemi/config.yaml, with SERVEMI__<SETTING> or a flag",
    ),
    "importer": (
        "an importer setting",
        "in an `importer:` section, with SERVEMI__IMPORTER__<SETTING> or a flag",
    ),
}

#: The first segment of every field path of each scope (a document's top-level keys).
SCOPE_TOP_LEVEL: dict[str, frozenset[str]] = {
    "spec": frozenset(
        {
            "servemi_spec",
            "metadata",
            "environment",
            "artifacts",
            "model",
            "$defs",
            "io",
            "examples",
            "integrity",
        }
    ),
    "package": frozenset({"packager", "package", "target", "archive", "deb", "rest", "integrity"}),
    "runtime": frozenset(
        {"device", "codec", "artifacts_dir", "artifact_sources", "log", "inference_args", "env"}
    ),
    "servemi": frozenset(
        {"log", "specs_dir", "packages_dir", "archive_dir", "cache_dir", "import", "packaging", "env"}
    ),
    "importer": frozenset({"importer"}),
}

#: Leaf names that can only belong to one scope, wherever they are written.
_LEAVES = {
    "runtime": ("device", "codec", "artifacts_dir", "artifact_sources", "host", "port", "model_command"),
    "package": (
        "install_root", "maintainer", "release", "arch", "package_source", "env_prefix", "target", "archive",
    ),
    "servemi": (
        "specs_dir", "packages_dir", "archive_dir", "cache_dir", "keep_failed_workspaces", "keep_failed_runs",
    ),
    "spec": ("dependencies", "devices", "batched", "artifacts", "examples"),
}  # fmt: skip


def scopes_of(path: tuple[str | int, ...], current: str) -> list[str]:
    """The other scopes a path belongs to; empty when it isn't recognisably another scope's."""
    first = path[0] if path and isinstance(path[0], str) else None
    found = [
        scope
        for scope, keys in SCOPE_TOP_LEVEL.items()
        if scope != current and first in keys and first not in SCOPE_TOP_LEVEL[current]
    ]
    if found:
        return found
    leaf = next((seg for seg in reversed(path) if isinstance(seg, str)), None)
    return [scope for scope, leaves in _LEAVES.items() if scope != current and leaf in leaves]


def explain_unknown(path: tuple[str | int, ...], current: str) -> str:
    """Why ``path`` isn't a field of scope ``current``: naming the scope it belongs to, if it is one."""
    others = scopes_of(path, current)
    if not others:
        return "unknown field"
    parts = [f"{SCOPES[scope][0]}, set it {SCOPES[scope][1]}" for scope in others]
    return "unknown field: it is " + "; or ".join(parts)
