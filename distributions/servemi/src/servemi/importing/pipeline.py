"""``servemi import``: the stages of MVP-V-005, in order.

settings → download → extract → levels → merge → workspace → validate → canonicalise → integrity →
finish. A failure after the spec name is known still writes a workspace, with the incomplete
suggested config and the sidecar and nothing else (R-FUNC-IMP-014).
"""

from __future__ import annotations

import dataclasses
import logging
import os
import platform
import shutil
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from servemi import __version__
from servemi.config.builders import build_spec_checked
from servemi.config.documents import check_assignments, env_level, importer_document, spec_document
from servemi.errors import EXIT_INVALID, ServemiError
from servemi.importers import load_importer
from servemi.importing.defaults import field_defaults, late_defaults, user_defaults_level
from servemi.importing.example_suggestion import suggest_examples
from servemi.importing.files import copy_files, resolve_files
from servemi.importing.suggested import is_suggested_config, render
from servemi.importing.workspace import (
    create_workspace,
    previous_successful,
    prune_failed,
    set_latest,
)
from servemi.interfaces import ArtifactCache, Extraction, Source
from servemi.settings import ServemiSettings
from servemi_spec import Spec, check_workspace, make_integrity, spec_data
from servemi_spec.names import ENVIRONMENT_NAME_MAX, KEBAB_NAME, METADATA_NAME_MAX
from servemi_spec.workspace import SPEC_FILE
from servemi_spec.yamlconf import (
    Assignment,
    FieldPath,
    Level,
    LevelError,
    Merged,
    dump_yaml,
    format_path,
    load_yaml_file,
    merge_levels,
    to_plain,
)

log = logging.getLogger("servemi")

__all__ = ["ImportRequest", "run_import"]

SIDECAR = "spec-provenance.yaml"
SUGGESTED = "suggested-config.yaml"
TIMESTAMP = "%Y-%m-%dT%H:%M:%SZ"


@dataclass
class ImportRequest:
    """Everything the command line and the environment gave an import."""

    source: str
    ref: str
    config: Sequence[Path]
    spec_flags: Level
    importer_flags: Level
    spec_files: Sequence[Level]
    importer_files: Sequence[Level]
    settings: ServemiSettings
    environ: Mapping[str, str]
    command: str = "import"
    stdout: Any = field(default_factory=lambda: sys.stdout)
    outcome: dict[str, Any] = field(default_factory=dict)  # filled in: ``workspace``


def _merge(levels: Sequence[Level]) -> Merged:
    try:
        return merge_levels(levels)
    except LevelError as error:
        raise ServemiError(error.errors) from None


def _env_assignments(document: Any, environ: Mapping[str, str]) -> Level:
    """The environment level, without the variables that name no field (the start-up check has
    already failed or warned about them)."""
    level = env_level(document, environ)
    bad = {id(item) for item, _ in check_assignments(document, level.assignments)}
    return Level(level.name, [a for a in level.assignments if id(a) not in bad])


# --- importer settings --------------------------------------------------------------------------


def _importer_levels(
    request: ImportRequest, settings_model: type[BaseModel], extracted: Sequence[Assignment]
) -> list[Level]:
    defaults = [
        Assignment(("importer", name), info.default, "default")
        for name, info in settings_model.model_fields.items()
        if info.default is not None and info.default is not ...
    ]
    document = importer_document(request.source)
    return [
        Level("importer defaults", defaults),
        Level("importer extracted", list(extracted)),
        _env_assignments(document, request.environ),
        *request.importer_files,
        request.importer_flags,
    ]


def _importer_settings(model: type[BaseModel], merged: Merged) -> BaseModel:
    try:
        return model.model_validate(merged.data.get("importer", {}))
    except ValidationError as error:
        lines = []
        for item in error.errors():
            lines.append(f"importer.{'.'.join(str(p) for p in item['loc'])}: {item['msg']}")
        raise ServemiError(lines) from None


# --- the run ------------------------------------------------------------------------------------


def _spec_name(data: Mapping[str, Any]) -> str | None:
    """``<metadata.name>-<environment.name>``, or None when the name can't make a directory."""
    metadata, environment = data.get("metadata"), data.get("environment")
    name = metadata.get("name") if isinstance(metadata, dict) else None
    if not (isinstance(name, str) and KEBAB_NAME.match(name) and len(name) <= METADATA_NAME_MAX):
        return None
    env = environment.get("name") if isinstance(environment, dict) else None
    if env is None:
        return name
    if isinstance(env, str) and KEBAB_NAME.match(env) and len(env) <= ENVIRONMENT_NAME_MAX:
        return f"{name}-{env}"
    return None


def _lookup(data: Any, path: FieldPath) -> Any:
    for part in path:
        if isinstance(part, int):
            if not isinstance(data, list) or part >= len(data):
                raise KeyError(path)
            data = data[part]
        else:
            if not isinstance(data, dict) or part not in data:
                raise KeyError(path)
            data = data[part]
    return data


def _gap(data: Mapping[str, Any], path: FieldPath) -> bool:
    try:
        _lookup(data, path)
    except KeyError:
        return True
    return False


def _given(levels: Sequence[Level]) -> dict[str, Any]:
    """The examples the levels other than the extracted one give: what extraction may read."""
    only = [
        Level(level.name, [a for a in level.assignments if a.path and a.path[0] == "examples"])
        for level in levels
    ]
    try:
        return {"examples": merge_levels(only).data.get("examples")}
    except LevelError:
        return {}  # the real merge reports it


@dataclass
class _Outcome:
    problems: list[str] = field(default_factory=list)
    gaps: list[FieldPath] = field(default_factory=list)  # in the order found, without repeats

    def gap(self, path: FieldPath) -> None:
        if path not in self.gaps:
            self.gaps.append(path)


def _validate(
    merged: Merged,
    extraction: Extraction,
    importer: Any,
    files_errors: Sequence[str],
) -> tuple[Spec | None, _Outcome]:
    outcome = _Outcome()
    outcome.problems.extend(extraction.errors)
    outcome.problems.extend(files_errors)
    spec, found = build_spec_checked(merged.data)
    for location, kind, line in found:
        if kind == "missing":
            outcome.gap(location)
        else:
            outcome.problems.append(line)
    for path in extraction.notes:
        if path[0] == "importer":
            continue
        if _gap(merged.data, path):
            outcome.gap(path)
    outcome.problems.extend(importer.check(merged.data, extraction))
    return spec, outcome


def _importer_gaps(extraction: Extraction, merged: Merged) -> list[FieldPath]:
    return [path for path in extraction.notes if path[0] == "importer" and _gap(merged.data, path)]


def run_import(request: ImportRequest) -> int:
    importer = load_importer(request.source)
    settings = request.settings
    cache = ArtifactCache(settings.cache_dir)

    # 1 settings
    pre = _importer_levels(request, importer.settings_model, [])
    importer_settings = _importer_settings(importer.settings_model, _merge(pre))
    # 2 download
    source = importer.download(request.ref, importer_settings, cache)
    source = dataclasses.replace(
        source, skip=tuple(p.resolve() for p in (settings.specs_dir, settings.packages_dir))
    )

    # 3 extract: the examples the other levels give are what it reads besides the code
    spec_document_ = spec_document()
    user = user_defaults_level(request.environ)
    shared_defaults = field_defaults()
    others: list[Level] = [
        Level("defaults", [a for a, _ in shared_defaults]),
        *([user] if user else []),
        _env_assignments(spec_document_, request.environ),
        *request.spec_files,
        request.spec_flags,
    ]
    extraction = importer.extract(source, importer_settings, _given(others))

    # 4 levels, 5 merge
    applied = {a.path: (a.value, reason) for a, reason in [*shared_defaults, *extraction.defaults]}
    levels: list[Level] = [
        Level("defaults", [a for a, _ in [*shared_defaults, *extraction.defaults]]),
        *([user] if user else []),
        Level("extracted", extraction.extracted),
        _env_assignments(spec_document_, request.environ),
        *request.spec_files,
        request.spec_flags,
    ]
    merged = _merge(levels)
    importer_merged = _merge(_importer_levels(request, importer.settings_model, extraction.importer))
    importer_settings = _importer_settings(importer.settings_model, importer_merged)
    for path, value, reason in late_defaults(merged):
        applied[path] = (value, reason)
    _report_environment(merged)
    _report_defaults(merged, applied)

    copies, file_errors = resolve_files(
        merged.data, source.root, (settings.specs_dir,), [p.resolve().parent for p in request.config]
    )
    spec, outcome = _validate(merged, extraction, importer, file_errors)
    importer_gaps = _importer_gaps(extraction, importer_merged)
    for path in importer_gaps:
        outcome.gap(path)

    name = _spec_name(merged.data)
    if name is None:  # nothing is written: the error lists what is missing
        raise ServemiError(_failure_lines(outcome, extraction, None, 0), exit_code=EXIT_INVALID)

    now = datetime.now(UTC)
    workspace = create_workspace(settings.specs_dir, name, now)
    suggested_files = _suggested_files(request.config)
    ok = spec is not None and not outcome.problems and not outcome.gaps
    integrity: dict[str, Any] | None = None
    spec_text: str | None = None
    if ok:
        assert spec is not None
        try:
            declared = frozenset(
                c.source.relative_to(source.root).as_posix()
                for c in copies
                if c.source.is_relative_to(source.root)
            )
            source = dataclasses.replace(source, declared=declared)
            code = workspace / spec.model.code.dir
            importer.canonicalise(source, importer_settings, spec, code, extraction)
            copy_files(copies, workspace)
            data = spec_data(spec)
            integrity = make_integrity(data, code)
            data["integrity"] = integrity
            spec_text = _spec_text(data)
        except ServemiError as error:
            outcome.problems.extend(error.messages)
            ok = False
    if not ok:
        for directory in ("code", "bundled", "examples"):
            shutil.rmtree(workspace / directory, ignore_errors=True)
        # a stopgap (MVP-D-052): the example files the suggested config names by their workspace path
        # (`examples/<name>`) are carried into the failed run, so passing it back finds them beside it
        copy_files([c for c in copies if c.carried], workspace)
    previous = previous_successful(workspace.parent, workspace)
    generated_at = _generated_at(previous, integrity, now)

    suggestions = {p: v for p, v in extraction.suggestions.items() if not ok and p in outcome.gaps}
    if ("metadata", "authors") in outcome.gaps and ("metadata", "authors") not in suggestions:
        suggestions[("metadata", "authors")] = [{"name": "", "email": None}]  # the shape: a list of authors
    if (
        not ok
        and ("examples",) in outcome.gaps
        and ("examples",) not in suggestions
        and not any(g[0] == "io" for g in outcome.gaps)
    ):
        made = suggest_examples(merged.data.get("io"), workspace)
        if made:
            suggestions[("examples",)] = made
    suggested = render(
        command=f"{request.command} {request.source}",
        written_at=generated_at,
        spec=merged,
        importer=importer_merged,
        missing=[p for p in outcome.gaps if p[0] != "importer"],
        importer_missing=[p for p in outcome.gaps if p[0] == "importer"],
        suggestions=suggestions,
        suggested_files=suggested_files,
        config_files=_config_references(request.config, suggested_files, workspace),
    )
    (workspace / SUGGESTED).write_text(suggested.text, encoding="utf-8")
    (workspace / SIDECAR).write_text(
        _sidecar(request, importer, importer_settings, source, extraction, integrity, generated_at),
        encoding="utf-8",
    )
    if ok:
        assert spec_text is not None
        (workspace / SPEC_FILE).write_text(spec_text, encoding="utf-8")
        problems = check_workspace(workspace)[1]
        if problems:  # the import wrote something its own validator rejects: a bug, not user input
            raise RuntimeError("the written workspace doesn't validate: " + "; ".join(problems))
        _report_changes(previous, workspace)
    set_latest(workspace)
    prune_failed(workspace.parent, settings.import_.keep_failed_workspaces)

    shown = _display(workspace)
    if ok:
        request.outcome["workspace"] = workspace
        request.stdout.write(f"imported {name} into {shown}\n")
        request.stdout.write(
            f"suggested config: {_display(workspace / SUGGESTED)} "
            f"({suggested.suggestions} suggestion{'' if suggested.suggestions == 1 else 's'})\n"
        )
        return 0
    raise ServemiError(
        _failure_lines(outcome, extraction, workspace, suggested.suggestions),
        exit_code=EXIT_INVALID,
    )


# --- helpers ------------------------------------------------------------------------------------


def _display(path: Path) -> str:
    try:
        return os.path.relpath(path)
    except ValueError:
        return str(path)


def _spec_text(data: dict[str, Any]) -> str:
    from servemi_spec import SPEC_HEADER

    return f"{SPEC_HEADER}\n{dump_yaml(data)}"


def _failure_lines(
    outcome: _Outcome, extraction: Extraction, workspace: Path | None, suggestions: int
) -> list[str]:
    lines: list[str] = []
    if outcome.gaps:
        names = ", ".join(format_path(p) for p in outcome.gaps)
        lines.append(f"{len(outcome.gaps)} field{'' if len(outcome.gaps) == 1 else 's'} missing: {names}")
        for path in outcome.gaps:
            if path in extraction.notes:
                lines.append(f"{format_path(path)}: {extraction.notes[path]}")
    lines.extend(outcome.problems)
    if workspace is None:
        lines.append("nothing was written: the spec name (metadata.name) is not known")
    else:
        lines.append(
            f"wrote the suggested config {_display(workspace / SUGGESTED)} "
            f"({suggestions} suggestion{'' if suggestions == 1 else 's'}); "
            "fix it and pass it back with --config"
        )
    return lines


def _report_environment(merged: Merged) -> None:
    """``env: <path> = <value> (<variable>)`` for every spec value taken from the environment."""
    for path, origin in merged.origins.items():
        if origin.startswith("env:"):
            value = _lookup(merged.data, path)
            shown = value if isinstance(value, str) else dump_yaml({"v": value}).removeprefix("v: ").strip()
            sys.stderr.write(f"env: {format_path(path)} = {shown} ({origin.removeprefix('env:')})\n")


def _report_defaults(merged: Merged, applied: Mapping[FieldPath, tuple[Any, str]]) -> None:
    """``default: <path> = <value> (<reason>)`` for every default that stayed (R-FUNC-IMP-005)."""
    for path, origin in merged.origins.items():
        if origin == "default" and path in applied:
            value, reason = applied[path]
            if (
                path[0] == "io" and path[-1] == "description" and len(path) == 4
            ):  # MVP-D-048: say it, don't log it
                log.warning(f"{format_path(path[:-1])}: no description (set {format_path(path)})")
                continue
            log.info(f"default: {format_path(path)} = {_flow(value)} ({reason})")


def _flow(value: Any) -> str:
    import json

    return (
        json.dumps(value, ensure_ascii=False)
        if isinstance(value, (dict, list))
        else dump_yaml({"v": value}).removeprefix("v: ").strip()
    )


def _suggested_files(paths: Sequence[Path]) -> set[str]:
    found: set[str] = set()
    for path in paths:
        try:
            with path.open(encoding="utf-8") as stream:
                if is_suggested_config(stream.readline()):
                    found.add(str(path))
        except (OSError, UnicodeDecodeError):
            continue
    return found


def _config_references(paths: Sequence[Path], suggested: set[str], workspace: Path) -> list[str]:
    return [os.path.relpath(p, workspace) for p in paths if str(p) not in suggested]


def _generated_at(previous: Path | None, integrity: Mapping[str, Any] | None, now: datetime) -> str:
    """The time of the run, unless the previous successful run's spec is identical (R-FUNC-IMP-009)."""
    if previous is not None and integrity is not None:
        try:
            before = to_plain(load_yaml_file(previous / SPEC_FILE))
            sidecar = to_plain(load_yaml_file(previous / SIDECAR))
            if before.get("integrity") == integrity:
                return str(sidecar["meta"]["generated_at"])
        except (OSError, KeyError, TypeError, ValueError):
            pass
    return now.strftime(TIMESTAMP)


def _sidecar(
    request: ImportRequest,
    importer: Any,
    importer_settings: BaseModel,
    source: Source,
    extraction: Extraction,
    integrity: Mapping[str, Any] | None,
    generated_at: str,
) -> str:
    meta = {
        "servemi_version": __version__,
        "importer": {"name": importer.name, "distribution": importer.distribution, "version": __version__},
        "importer_settings": importer_settings.model_dump(mode="json"),
        "model_ref": source.ref,
        "resolved_revision": source.revision,
        "python": platform.python_version(),
        "platform": f"{sys.platform}-{platform.machine()}",
        "libraries": extraction.meta.get("libraries", {}),
        "license_evidence": extraction.license_evidence,
        "spec_hash": integrity["spec"] if integrity else None,
        "generated_at": generated_at,
    }
    return dump_yaml({"meta": meta})


def _checksums(spec: Mapping[str, Any]) -> dict[str, str]:
    found: dict[str, str] = {}
    for name, artifact in (spec.get("artifacts") or {}).items():
        if "files" in artifact:
            for file, entry in artifact["files"].items():
                found[f"{name}/{file}"] = entry["sha256"]
        else:
            found[name] = artifact["sha256"]
    return found


def _report_changes(previous: Path | None, workspace: Path) -> None:
    """Artifacts whose checksum differs from the previous successful run's (R-FUNC-IMP-002)."""
    if previous is None:
        return
    try:
        before = _checksums(to_plain(load_yaml_file(previous / SPEC_FILE)))
        after = _checksums(to_plain(load_yaml_file(workspace / SPEC_FILE)))
    except (OSError, KeyError, TypeError, ValueError):
        return
    for name in sorted(set(before) & set(after)):
        if before[name] != after[name]:
            log.warning(
                f"artifact {name} changed since {previous.name}: sha256 {before[name]} -> {after[name]}"
            )
