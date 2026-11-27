"""The internal protocols between ServeMI and its importers (MVP-V-004). No stability promise."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar, Protocol

from pydantic import BaseModel

from servemi_spec import Spec
from servemi_spec._runtime.yamlconf import Assignment, FieldPath

__all__ = [
    "ArtifactCache",
    "Extraction",
    "Importer",
    "LockRequest",
    "Packager",
    "Sidecars",
    "Source",
    "TestOutcome",
]


@dataclass(frozen=True)
class ArtifactCache:
    """``<cache_dir>/artifacts/sha256/<hash>``: where downloads go (MVP-D-014)."""

    root: Path

    def path_for(self, sha256: str) -> Path:
        return self.root / "artifacts" / "sha256" / sha256


@dataclass(frozen=True)
class Source:
    """What ``download`` resolved: the files an importer reads, and the revision they are at."""

    root: Path  # the model's directory (user code, bundled and example files)
    ref: str  # as the user gave it
    revision: str | None  # git:<sha>[-dirty] for a directory in git, else None
    skip: tuple[Path, ...] = ()  # directories of the model's tree that aren't its code (the workspaces)
    declared: frozenset[str] = frozenset()  # non-code files the spec declares (bundled, examples)


@dataclass
class Extraction:
    """What an importer read from a source, level by level (MVP-V-005).

    ``extracted`` and ``defaults`` are assignments on the spec; ``importer`` holds the importer's own
    settings it worked out (the pure-Python entry class). ``notes`` give the reason a field is a gap:
    the field is reported when no level fills it. ``suggestions`` are only ever written to the
    suggested config. ``errors`` are problems that can't be fixed by filling a field (an annotation
    that can't be represented); ``state`` is what ``canonicalise`` needs from ``extract``.
    """

    extracted: list[Assignment] = field(default_factory=list)
    defaults: list[tuple[Assignment, str]] = field(default_factory=list)  # with the reason
    importer: list[Assignment] = field(default_factory=list)
    suggestions: dict[FieldPath, Any] = field(default_factory=dict)
    notes: dict[FieldPath, str] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)  # library versions the extraction read
    license_evidence: dict[str, Any] | None = None
    state: Any = None


class Importer(Protocol):
    name: ClassVar[str]
    distribution: ClassVar[str]
    settings_model: ClassVar[type[BaseModel]]

    def download(self, ref: str, settings: BaseModel, cache: ArtifactCache) -> Source:
        """Resolve ``ref`` and its revision; download remote files into the cache; never runs model code."""

    def extract(self, source: Source, settings: BaseModel, given: dict[str, Any]) -> Extraction:
        """Read the source. ``given`` is the part of the spec that levels other than the extracted one
        set and that extraction needs: ``{"examples": [...]}``."""

    def check(self, spec_data: dict[str, Any], extraction: Extraction) -> list[str]:
        """What the merged data must satisfy that only the importer's source knows."""

    def canonicalise(
        self, source: Source, settings: BaseModel, spec: Spec, code: Path, extraction: Extraction
    ) -> None:
        """After a successful merge: copy user code into ``code`` and write the steps module there."""


@dataclass(frozen=True)
class LockRequest:
    """One lock a packager needs (MVP-V-007): the file it is written to, and its resolution inputs."""

    filename: str  # ``pylock.toml``, ``pylock-rest.toml``
    dependencies: tuple[str, ...]
    python: str  # the lowest patch release of the target minor version the spec admits
    index: str | None
    platform: str = "x86_64-manylinux_2_28"

    def inputs(self) -> dict[str, Any]:
        return {
            "dependencies": list(self.dependencies),
            "python": self.python,
            "index": self.index,
            "platform": self.platform,
        }


@dataclass(frozen=True)
class Sidecars:
    """The provenance sidecars copied verbatim into every package (R-BUILD-002)."""

    spec: Path  # spec-provenance.yaml, or None-like (a missing file is ``Path`` that doesn't exist)
    package_config: Path  # package-config-provenance.yaml


@dataclass(frozen=True)
class TestOutcome:
    """What testing one distributable found (MVP-V-011)."""

    __test__ = False  # not a pytest class

    status: str  # passed | failed | not-tested
    reason: str | None = None
    examples: tuple[tuple[str, str], ...] = ()  # (name, passed|failed)
    output: str = ""


class Packager(Protocol):
    name: ClassVar[str]
    distribution: ClassVar[str]
    config_model: ClassVar[type[BaseModel]]

    def config_defaults(self, spec: Spec) -> dict[tuple[str | int, ...], Any]:
        """The values the config stage fills in when nothing sets them (MVP-V-003)."""

    def lock_requests(self, spec: Spec, config: Any) -> list[LockRequest]:
        """The locks the generated package needs; the model's environment, and for REST the server's."""

    def generate(
        self,
        spec: Spec,
        workspace: Path,
        config: Any,
        locks: dict[str, Path],
        sidecars: Sidecars,
        out: Path,
    ) -> None:
        """Write the package's source into ``out`` (``src/`` of the run)."""

    def assemble(self, src: Path, dist: Path) -> list[Path]:
        """Build the distributables from ``src`` into ``dist``; returns their paths."""

    def test(self, distributable: Path, run: Path, *, artifact_cache: Path | None = None) -> TestOutcome:
        """Install the distributable in a clean environment and run its examples (MVP-V-011);
        ``artifact_cache`` is the directory of ServeMI's artifact cache (MVP-D-014)."""
