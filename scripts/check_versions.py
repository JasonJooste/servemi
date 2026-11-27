#!/usr/bin/env python3
# SPDX-License-Identifier: MIT-0
"""Fail unless every distribution has one version and pins its siblings at it (R-CM-001, R-INST-001).

With ``--tag vX.Y.Z`` (the release workflow) the version must also equal the tag, and the top entry
of ``CHANGELOG.md`` must be that version (R-CM-003).
"""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def problems(root: Path = ROOT, tag: str | None = None) -> list[str]:
    found: list[str] = []
    projects: dict[str, tuple[str, list[str]]] = {}
    for path in sorted(root.glob("distributions/*/pyproject.toml")):
        project = tomllib.loads(path.read_text(encoding="utf-8"))["project"]
        projects[project["name"]] = (project["version"], project.get("dependencies", []))
    versions = {version for version, _ in projects.values()}
    if len(versions) != 1:
        found.append(
            "distributions do not share one version: "
            + ", ".join(f"{name} {version}" for name, (version, _) in projects.items())
        )
    for name, (_, dependencies) in projects.items():
        for dependency in dependencies:
            match = re.match(r"([A-Za-z0-9_.-]+)\s*(.*)$", dependency)
            if match and match.group(1) in projects:
                other = match.group(1)
                wanted = f"=={projects[other][0]}"
                if match.group(2) != wanted:
                    found.append(f"{name} depends on {dependency!r}, expected {other}{wanted}")
    if tag is not None:
        version = tag.removeprefix("v")
        if versions != {version}:
            found.append(f"tag {tag} does not match the distributions' version {sorted(versions)}")
        changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
        if not re.search(rf"^## \[{re.escape(version)}\]", changelog, re.MULTILINE):
            found.append(f"CHANGELOG.md has no entry for {version}")
    return found


def main(argv: list[str]) -> int:
    tag = argv[argv.index("--tag") + 1] if "--tag" in argv else None
    bad = problems(tag=tag)
    for line in bad:
        print(line, file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
