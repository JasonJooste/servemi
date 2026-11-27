"""The internal protocols between ServeMI and its importers (MVP-V-004). No stability promise."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar, Protocol

from pydantic import BaseModel

from servemi_spec import Spec
from servemi_spec._runtime.yamlconf import Assignment, FieldPath

__all__ = ["ArtifactCache", "Extraction", "Importer", "Source"]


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
