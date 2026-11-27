# SPDX-License-Identifier: MIT-0
"""Accelerator build check (R-FUNC-INF-013): a CUDA build of torch is a warning in a CPU-only package."""

from __future__ import annotations

from collections.abc import Mapping
from importlib import metadata

__all__ = ["accelerator_warnings", "installed_versions"]

FAMILY = ("torch", "torchvision", "torchaudio")
CPU_INDEX = "https://download.pytorch.org/whl/cpu"


def installed_versions() -> dict[str, str]:
    found: dict[str, str] = {}
    for name in FAMILY:
        try:
            found[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            continue
    return found


def _build(version: str) -> str:
    """``cpu``, ``cu121``, ``rocm6.0``… the local part of a version, ``""`` when it has none."""
    return version.partition("+")[2]


def accelerator_warnings(package: str, versions: Mapping[str, str] | None = None) -> list[str]:
    """Warnings for a package that runs on the CPU only (the MVP's one device class)."""
    versions = installed_versions() if versions is None else versions
    builds = {name: _build(version) for name, version in versions.items() if name in FAMILY}
    fix = f"pip install --force-reinstall --index-url {CPU_INDEX} {' '.join(sorted(builds))}"
    out: list[str] = []
    accelerated = {name: build for name, build in builds.items() if build and build != "cpu"}
    if accelerated:
        listing = ", ".join(f"{name} ({build})" for name, build in sorted(accelerated.items()))
        out.append(
            f"{package} runs on the CPU only, but an accelerator build is installed: {listing}; "
            f"install the CPU build with `{fix}`"
        )
    elif len({build or "cpu" for build in builds.values()}) > 1:
        listing = ", ".join(f"{name} ({build or 'default'})" for name, build in sorted(builds.items()))
        out.append(
            f"{package}: the installed {', '.join(sorted(builds))} come from different builds: {listing}; "
            f"reinstall them from one index, e.g. `{fix}`"
        )
    return out
