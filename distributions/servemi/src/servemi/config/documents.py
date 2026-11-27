"""The documents ServeMI builds from levels, and the checks every level goes through.

A *document* is a pydantic model that levels write into: the spec, the package config, the
importer's settings, and ServeMI's own settings. Each level (a file, the environment, flags) is
checked on its own before the merge: every path must exist, and a path that exists in another
scope is explained as such (R-FUNC-CFG-003). Values are validated once, on the merged result
(R-FUNC-IMP-011).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from servemi.config.paths import path_exists, string_mode
from servemi.errors import ServemiError
from servemi_spec._runtime.yamlconf import (
    Assignment,
    FieldPath,
    Level,
    LevelError,
    YamlError,
    assignments_from_env,
    assignments_from_flags,
    assignments_from_mapping,
    env_names,
    explain_unknown,
    format_path,
    load_yaml_file,
    to_plain,
)
from servemi_spec.partial import make_partial

ENV_PREFIX = "SERVEMI"
#: The second segment of an environment variable that belongs to a document, not to the settings.
DOCUMENT_SEGMENTS = {"spec": "SPEC", "package": "PACKAGE", "importer": "IMPORTER"}


@dataclass(frozen=True)
class Document:
    """A model that levels write into."""

    scope: str  # spec | package | importer | servemi (see SCOPES in yamlconf)
    models: tuple[type[BaseModel], ...]  # the full models: their fields are the document's
    forbidden: frozenset[str] = frozenset()  # top-level keys no level may set (``integrity``)
    forbidden_flags: frozenset[str] = frozenset()  # top-level keys that are not field flags (``packager``)

    @property
    def partial(self) -> type[BaseModel]:
        return make_partial(*self.models)

    @property
    def env_prefix(self) -> str:
        segment = DOCUMENT_SEGMENTS.get(self.scope)
        return f"{ENV_PREFIX}__{segment}" if segment else ENV_PREFIX

    def string_mode(self, path: FieldPath) -> str | None:
        for model in self.models:
            mode = string_mode(model, path)
            if mode is not None:
                return mode
        return None

    def first_segments(self) -> frozenset[str]:
        names: set[str] = set()
        for model in self.models:
            for name, info in model.model_fields.items():
                names.add(info.alias or name)
        return frozenset(names - self.forbidden_flags)


def spec_document() -> Document:
    from servemi_spec import Spec

    return Document("spec", (Spec,), forbidden=frozenset({"integrity"}))


def package_document() -> Document:
    from servemi.package_config import DebConfig, PythonConfig, RestConfig

    # ``packager`` is the command's --packager option, not a field flag.
    return Document(
        "package",
        (PythonConfig, DebConfig, RestConfig),
        forbidden=frozenset({"integrity"}),
        forbidden_flags=frozenset({"packager"}),
    )


def importer_document(source: str | None = None) -> Document:
    """The ``importer:`` section: the named importer's settings, or any importer's when ``source``
    is None or not an importer (that is reported by the import itself)."""
    from servemi.importer_settings import ImporterDocument, importer_document_model

    model = importer_document_model(source)
    return Document("importer", (model if model is not None else ImporterDocument,))


def settings_document() -> Document:
    from servemi.settings import ServemiSettings

    return Document("servemi", (ServemiSettings,))


def describe_origin(origin: str) -> str:
    kind, _, detail = origin.partition(":")
    return {"env": detail, "flag": detail, "file": detail}.get(kind, origin)


def check_assignments(document: Document, assignments: Sequence[Assignment]) -> list[tuple[Assignment, str]]:
    """The assignments whose path isn't a field of ``document``, each with the message to give."""
    bad: list[tuple[Assignment, str]] = []
    for item in assignments:
        path = item.path
        if isinstance(path[0], str) and path[0] in document.forbidden:
            bad.append((item, _where(item, f"`{path[0]}` is computed by ServeMI; no level can set it")))
            continue
        count = path_exists(document.partial, path)
        if count < len(path):
            missing = format_path(path)
            hint = explain_unknown(path, document.scope)
            text = f"no field `{missing}`"
            if hint != "unknown field":
                text += "; " + hint.removeprefix("unknown field: ")
            bad.append((item, _where(item, text)))
    return bad


def _where(item: Assignment, text: str) -> str:
    kind, _, detail = item.origin.partition(":")
    if kind == "env":
        return f"unknown environment variable {detail} ({text})"
    if kind == "flag":
        return f"unknown flag {detail} ({text})"
    return f"{detail}: {text}" if detail else text


def env_level(document: Document, environ: Mapping[str, str]) -> Level:
    skip = [] if document.scope in DOCUMENT_SEGMENTS else list(DOCUMENT_SEGMENTS.values())
    mode = document.string_mode
    if document.scope == "importer":

        def mode(path: FieldPath) -> str | None:
            return document.string_mode(("importer", *path))

    try:
        items = assignments_from_env(environ, document.env_prefix, string_mode=mode, skip_second=skip)
    except LevelError as error:
        raise ServemiError(error.errors) from None
    if document.scope == "importer":  # SERVEMI__IMPORTER__ENTRY is `importer.entry`, as in a file
        items = [Assignment(("importer", *item.path), item.value, item.origin) for item in items]
    return Level("environment", items)


def flag_level(document: Document, flags: Sequence[tuple[str, str]]) -> Level:
    try:
        items = assignments_from_flags(flags, string_mode=document.string_mode)
    except LevelError as error:
        raise ServemiError(error.errors) from None
    return Level("flags", items)


def check_package_config_integrity(path: Path, data: Mapping[str, Any]) -> list[str]:
    """A package config written by ``servemi package`` carries an integrity block: a hand edit
    fails it (R-FUNC-CFG-004). Returns the problems; the block itself is never an input."""
    from servemi_spec import spec_hash

    block = data.get("integrity")
    expected = block.get("package_config") if isinstance(block, Mapping) else None
    if not isinstance(expected, str):
        return [f"{path}: integrity.package_config: the integrity block is malformed (expected a sha256)"]
    found = spec_hash(data)
    if found != expected:
        return [
            f"{path}: integrity.package_config: the package config changed since it was written "
            f"(checksum was {expected}, is now {found}); edit the suggested package config instead"
        ]
    return []


def load_config_files(
    paths: Sequence[Path],
    documents: Mapping[str, Document],
    *,
    verify_integrity: Callable[[Path, Mapping[str, Any]], list[str]] | None = None,
) -> dict[str, list[Level]]:
    """Read ``--config`` files; each top-level key goes to the document that has it.

    A key no document has fails, naming the scope it belongs to when it belongs to one: ``device``
    in a spec, ``log`` next to an importer's settings (R-FUNC-CFG-003).
    """
    levels: dict[str, list[Level]] = {scope: [] for scope in documents}
    errors: list[str] = []
    for path in paths:
        try:
            data = load_yaml_file(path)
        except FileNotFoundError:
            errors.append(f"{path}: no such file")
            continue
        except YamlError as error:
            errors.append(str(error))
            continue
        if data is None:
            data = {}
        if not isinstance(data, dict):
            errors.append(f"{path}: a config file is a mapping of fields (got {type(data).__name__})")
            continue
        if verify_integrity is not None and "integrity" in data:
            problems = verify_integrity(path, data)
            if problems:
                errors.extend(problems)
                continue
            data = {key: value for key, value in data.items() if key != "integrity"}
        parts: dict[str, dict[str, Any]] = {scope: {} for scope in documents}
        for key, value in data.items():
            owner = next(
                (scope for scope, doc in documents.items() if key in _top_level(doc)),
                None,
            )
            if owner is None:
                errors.append(f"{path}: {key}: {explain_unknown((str(key),), _primary(documents))}")
            else:
                parts[owner][key] = value
        for scope, part in parts.items():
            if part:
                levels[scope].append(
                    Level(f"file {path}", assignments_from_mapping(to_plain(part), f"file:{path}"))
                )
    if errors:
        raise ServemiError(errors)
    return levels


def _top_level(document: Document) -> frozenset[str]:
    names: set[str] = set()
    for model in document.models:
        for name, info in model.model_fields.items():
            names.add(info.alias or name)
    return frozenset(names)


def _primary(documents: Mapping[str, Document]) -> str:
    return next(iter(documents))


def raise_unknown(bad: Sequence[tuple[Assignment, str]]) -> None:
    if bad:
        raise ServemiError([message for _, message in bad])


def unknown_env(document: Document, environ: Mapping[str, str]) -> list[tuple[Assignment, str]]:
    """The environment variables under the document's prefix that name no field."""
    return check_assignments(document, env_level(document, environ).assignments)


def env_variable_names(document: Document, environ: Mapping[str, str]) -> list[str]:
    skip = [] if document.scope in DOCUMENT_SEGMENTS else list(DOCUMENT_SEGMENTS.values())
    return env_names(environ, document.env_prefix, skip_second=skip)
