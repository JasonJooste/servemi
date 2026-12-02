"""The spec's pydantic models (MVP-V-002).

The models mirror the written spec exactly: ``extra="forbid"`` everywhere, and every key a complete
spec has is required, even when its value may be ``null`` (an "optional" field is written as an
explicit ``null`` or an empty list). A key that only applies to some variants (``path`` on a bundled
artifact, ``minimum`` on a numeric column, ``name``/``min``/``max`` on a resizable dimension, a
``description``) is simply absent elsewhere; the dump keeps what was loaded (``exclude_unset``).
"""

from __future__ import annotations

import ipaddress
import posixpath
from collections.abc import Mapping
from typing import Annotated, Any, Literal
from urllib.parse import urlparse

from packaging.licenses import InvalidLicenseExpression, canonicalize_license_expression
from packaging.requirements import InvalidRequirement, Requirement
from packaging.specifiers import InvalidSpecifier, SpecifierSet
from packaging.utils import canonicalize_name
from packaging.version import InvalidVersion, Version
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StringConstraints,
    ValidationError,
    WrapValidator,
    model_validator,
)
from pydantic_core import InitErrorDetails, PydanticCustomError

from servemi_spec import export, pykind
from servemi_spec.jsonvalid import validate as validate_json
from servemi_spec.names import (
    DESCRIPTION_MAX,
    ENTRY,
    ENVIRONMENT_NAME_MAX,
    EXAMPLE_NAME,
    METADATA_NAME_MAX,
    MODULE_PATH,
    SHA256,
    check_kebab_name,
    check_snake_name,
)

SPEC_VERSION = "0"
SPEC_VERSION_MESSAGE = "this ServeMI reads spec version 0; re-import the model"

SUPPORTED_PYTHONS = ("3.11", "3.12", "3.13", "3.14", "3.15")
MIN_PYTHON = (3, 11)
DEVICE_CLASSES = ("cpu",)  # MVP: cuda arrives in P3

BUNDLED_FILE_MAX = 10 * 1024 * 1024
BUNDLED_TOTAL_MAX = 50 * 1024 * 1024

#: Dependencies that need an accelerator index, and the index the importer defaults to (MVP-V-005).
INDEX_TABLE = {
    "torch": "https://download.pytorch.org/whl/cpu",
    "torchvision": "https://download.pytorch.org/whl/cpu",
    "torchaudio": "https://download.pytorch.org/whl/cpu",
}

DTYPES = ("bool", "uint8", "int8", "int16", "int32", "int64", "float16", "float32", "float64")
COLUMN_TYPES = ("bool", "int", "float", "str", "datetime", "date")
TENSOR_FILE_SUFFIXES = (".npy", ".safetensors")
TABLE_FILE_SUFFIXES = (".parquet", ".csv")
PYTHON_FILE_SUFFIXES = (".json",)

_UNIMPLEMENTED_SCHEMES = ("s3", "gs", "hf")


# --- helpers -------------------------------------------------------------------------------


def _check_name(value: str) -> str:
    return check_snake_name(value)


def _number(value: Any) -> Any:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"wrong type: got {_describe_type(value)} (expected a number)")
    return value


def _describe_type(value: Any) -> str:
    return {
        bool: "a boolean",
        str: "a string",
        list: "a list",
        dict: "a mapping",
        type(None): "null",
    }.get(type(value), type(value).__name__)


def _non_negative(value: Any) -> Any:
    _number(value)
    if value < 0:
        raise ValueError(f"{value!r} is out of range (expected at least 0)")
    return value


Number = Annotated[Any, AfterValidator(_number)]
NonNegativeNumber = Annotated[Any, AfterValidator(_non_negative)]


def _sha256(value: str) -> str:
    if not SHA256.match(value):
        raise ValueError(f"{value!r} is not a sha256 (expected 64 lowercase hex characters)")
    return value


def _example_name(value: str) -> str:
    if not EXAMPLE_NAME.match(value):
        raise ValueError(
            f"{value!r} is not a valid example name (expected lowercase letters, digits, '_' and '-', "
            "starting with a letter or digit)"
        )
    return value


def _entry(value: str) -> str:
    if not ENTRY.match(value):
        raise ValueError(f"{value!r} is not 'module:Class' (expected e.g. knn.model:KnnModel)")
    return value


def _module(value: str) -> str:
    if not MODULE_PATH.match(value):
        raise ValueError(f"{value!r} is not a module name (expected e.g. _servemi_steps)")
    return value


Sha256 = Annotated[str, AfterValidator(_sha256)]
Name = Annotated[str, AfterValidator(_check_name)]
NonEmptyStr = Annotated[str, StringConstraints(min_length=1)]
Description = Annotated[str, StringConstraints(max_length=DESCRIPTION_MAX)]


def relative_posix_path(value: str) -> str:
    """A relative POSIX path that stays inside its directory."""
    if not value or "\\" in value or value.startswith("/") or "\x00" in value:
        raise ValueError(f"{value!r} must be a relative POSIX path")
    normal = posixpath.normpath(value)
    if normal != value or normal == "." or normal.startswith("../") or normal == "..":
        raise ValueError(f"{value!r} must be a normalised relative path without '..'")
    return value


def classify_source(source: str) -> Literal["https", "bundled", "development"]:
    """What kind of source a spec's artifact source is; raises ``ValueError`` when not allowed."""
    if source == "bundled":
        return "bundled"
    if "://" not in source:
        if not source.strip():
            raise ValueError("a source must not be empty")
        return "development"  # a local path
    parsed = urlparse(source)
    scheme = parsed.scheme.lower()
    if scheme in _UNIMPLEMENTED_SCHEMES:
        raise ValueError(f"{scheme}:// sources are not implemented yet")
    if scheme == "https":
        if not parsed.hostname:
            raise ValueError(f"{source!r} has no host")
        return "https"
    if scheme == "file":
        if not parsed.path:
            raise ValueError(f"{source!r} has no path")
        return "development"
    if scheme == "http":
        host = parsed.hostname or ""
        try:
            loopback = host == "localhost" or ipaddress.ip_address(host).is_loopback
        except ValueError:
            loopback = False
        if loopback:
            return "development"
        raise ValueError("http:// sources are only allowed for loopback hosts (development); use https://")
    raise ValueError(
        f"unsupported source scheme '{scheme}' (expected an https:// URL, 'bundled' or, for development, "
        "a local path, a file:// URL or an http:// URL to a loopback host)"
    )


def is_development_source(source: str) -> bool:
    return classify_source(source) == "development"


def check_python_specifier(text: str) -> str:
    """A PEP 440 specifier that admits a supported CPython and nothing below 3.11 (MVP-D-007)."""
    try:
        specifier = SpecifierSet(text)
    except InvalidSpecifier as error:
        raise ValueError(f"not a PEP 440 specifier ({error})") from None
    if not str(specifier):
        raise ValueError("must not be empty (expected e.g. '>=3.11')")

    below = [
        f"{major}.{minor}"
        for major, minor in [(2, 7)] + [(3, m) for m in range(0, MIN_PYTHON[1])]
        if minor_admitted(specifier, f"{major}.{minor}")
    ]
    if below:
        raise ValueError(f"admits Python {below[0]}; ServeMI needs 3.11 or later (expected e.g. '>=3.11')")
    if not any(minor_admitted(specifier, v) for v in SUPPORTED_PYTHONS):
        raise ValueError(
            f"admits none of the supported Pythons {', '.join(SUPPORTED_PYTHONS)} (expected e.g. '>=3.11')"
        )
    return text


def check_dependency(text: str) -> Requirement:
    """A PEP 508 requirement without URL, local version or marker; returns it parsed."""
    try:
        requirement = Requirement(text)
    except InvalidRequirement as error:
        raise ValueError(f"{text!r} is not a PEP 508 requirement ({error})") from None
    if requirement.url:
        raise ValueError(f"{text!r}: URL dependencies are not allowed (use a version range)")
    if requirement.marker is not None:
        raise ValueError(f"{text!r}: environment markers are not allowed")
    if not len(requirement.specifier):
        raise ValueError(f"{text!r}: needs a version range (e.g. {requirement.name}>=1.0,<2)")
    for specifier in requirement.specifier:
        if "+" in specifier.version:
            raise ValueError(f"{text!r}: local versions ('+…') are not allowed")
        if specifier.operator == "===":
            raise ValueError(f"{text!r}: arbitrary equality ('===') is not allowed")
    return requirement


def _check_license(value: str) -> str:
    try:
        canonicalize_license_expression(value)
    except InvalidLicenseExpression as error:
        raise ValueError(f"{value!r} is not an SPDX license expression ({error})") from None
    return value


def _check_version(value: str) -> str:
    try:
        Version(value)
    except InvalidVersion:
        raise ValueError(f"{value!r} is not a PEP 440 version") from None
    return value


def _problem_details(problems: list[tuple[tuple[str | int, ...], str]]) -> list[InitErrorDetails]:
    return [
        InitErrorDetails(
            type=PydanticCustomError("spec_problem", "{message}", {"message": message}),
            loc=loc,
            input=None,
        )
        for loc, message in problems
    ]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=False, protected_namespaces=())


# --- metadata and environment ---------------------------------------------------------------


class Author(_Model):
    name: NonEmptyStr
    email: NonEmptyStr | None


class Metadata(_Model):
    name: Annotated[str, AfterValidator(lambda v: check_kebab_name(v, METADATA_NAME_MAX))]
    version: Annotated[str, AfterValidator(_check_version)]
    description: NonEmptyStr
    authors: Annotated[list[Author], Field(min_length=1)]
    license: Annotated[str, AfterValidator(_check_license)]
    source: NonEmptyStr
    citation: NonEmptyStr | None
    tags: list[NonEmptyStr]


class System(_Model):
    apt: list[str]
    conda: list[str]

    @model_validator(mode="after")
    def _empty_in_the_mvp(self) -> System:
        problems: list[tuple[tuple[str | int, ...], str]] = []
        if self.apt:
            problems.append((("apt",), "apt system dependencies arrive in P3 (expected an empty list)"))
        if self.conda:
            problems.append((("conda",), "conda dependencies arrive in P5 (expected an empty list)"))
        if problems:
            raise ValidationError.from_exception_data("System", _problem_details(problems))
        return self


def _check_device(value: str) -> str:
    if value == "cuda" or value.startswith("cuda:"):
        raise ValueError(f"device class '{value}' arrives in P3 (expected cpu)")
    if value not in DEVICE_CLASSES:
        raise ValueError(f"unknown device class '{value}' (expected cpu)")
    return value


class Environment(_Model):
    name: Annotated[str, AfterValidator(lambda v: check_kebab_name(v, ENVIRONMENT_NAME_MAX))] | None
    python: Annotated[str, AfterValidator(check_python_specifier)]
    dependencies: list[str]
    index: NonEmptyStr | None
    devices: Annotated[list[Annotated[str, AfterValidator(_check_device)]], Field(min_length=1)]
    system: System

    @model_validator(mode="after")
    def _check(self) -> Environment:
        problems: list[tuple[tuple[str | int, ...], str]] = []
        seen: dict[str, int] = {}
        names: set[str] = set()
        for index, text in enumerate(self.dependencies):
            try:
                requirement = check_dependency(text)
            except ValueError as error:
                problems.append((("dependencies", index), str(error)))
                continue
            canonical = canonicalize_name(requirement.name)
            names.add(canonical)
            if canonical in seen:
                problems.append(
                    (
                        ("dependencies", index),
                        f"'{requirement.name}' is already listed (item {seen[canonical]})",
                    )
                )
            seen.setdefault(canonical, index)
        if len(set(self.devices)) != len(self.devices):
            problems.append((("devices",), "device classes must be unique"))
        if self.index is not None:
            parsed = urlparse(self.index)
            if parsed.scheme != "https" or not parsed.hostname:
                problems.append((("index",), "must be an https:// URL"))
            if not names & set(INDEX_TABLE):
                problems.append(
                    (
                        ("index",),
                        "must be null unless a dependency needs an accelerator index "
                        f"({', '.join(sorted(INDEX_TABLE))})",
                    )
                )
        if problems:
            raise ValidationError.from_exception_data("Environment", _problem_details(problems))
        return self


# --- artifacts ------------------------------------------------------------------------------


class _Checked(_Model):
    source: str
    sha256: Sha256
    size: Annotated[StrictInt, Field(gt=0)]


class FileArtifact(_Checked):
    path: str | None = None

    @model_validator(mode="after")
    def _check(self) -> FileArtifact:
        problems: list[tuple[tuple[str | int, ...], str]] = []
        try:
            kind = classify_source(self.source)
        except ValueError as error:
            problems.append((("source",), str(error)))
            kind = None
        has_path = "path" in self.model_fields_set
        if kind == "bundled":
            if not has_path or self.path is None:
                problems.append(
                    (("path",), "a bundled artifact needs 'path' (relative to the workspace's bundled/)")
                )
            else:
                try:
                    relative_posix_path(self.path)
                except ValueError as error:
                    problems.append((("path",), str(error)))
            if self.size > BUNDLED_FILE_MAX:
                problems.append(
                    (
                        ("size",),
                        f"a bundled file is at most {BUNDLED_FILE_MAX // 2**20} MiB (got {self.size} bytes); "
                        "use an upstream source",
                    )
                )
        elif kind is not None and has_path:
            problems.append((("path",), "only a bundled artifact has 'path'"))
        if problems:
            raise ValidationError.from_exception_data("FileArtifact", _problem_details(problems))
        return self


class GroupFile(_Checked):
    @model_validator(mode="after")
    def _check(self) -> GroupFile:
        try:
            kind = classify_source(self.source)
        except ValueError as error:
            raise ValidationError.from_exception_data(
                "GroupFile", _problem_details([(("source",), str(error))])
            ) from None
        if kind == "bundled":
            raise ValidationError.from_exception_data(
                "GroupFile",
                _problem_details([(("source",), "files of an artifact group can't be bundled in the MVP")]),
            )
        return self


class Group(_Model):
    files: Annotated[
        dict[Annotated[str, AfterValidator(relative_posix_path)], GroupFile], Field(min_length=1)
    ]


def _by_artifact_shape(value: Any, handler: Any) -> Any:
    if isinstance(value, Mapping):
        return (Group if "files" in value else FileArtifact).model_validate(value)
    return handler(value)


Artifact = Annotated[FileArtifact | Group, WrapValidator(_by_artifact_shape)]


# --- model section --------------------------------------------------------------------------


class ModelCode(_Model):
    dir: Annotated[str, AfterValidator(relative_posix_path)]
    entry: Annotated[str, AfterValidator(_entry)] | None
    steps: Annotated[str, AfterValidator(_module)]


class ModelSection(_Model):
    code: ModelCode
    inference_args: dict[Name, dict[str, Any]]


# --- IO kinds -------------------------------------------------------------------------------


class Dimension(_Model):
    name: Name
    min: Annotated[StrictInt, Field(ge=1)]
    max: Annotated[StrictInt, Field(ge=1)]

    @model_validator(mode="after")
    def _ordered(self) -> Dimension:
        if self.min > self.max:
            raise ValidationError.from_exception_data(
                "Dimension",
                _problem_details([(("min",), f"is greater than max (expected at most {self.max})")]),
            )
        return self


def _dimension(value: Any, handler: Any) -> Any:
    """A tensor dimension: an integer of at least 1, or a ``{name, min, max}`` mapping."""
    if isinstance(value, Mapping):
        return Dimension.model_validate(value)
    if isinstance(value, int) and not isinstance(value, bool):
        if value < 1:
            raise ValueError(f"{value!r} is out of range (expected at least 1)")
        return value
    raise ValueError(
        f"wrong type: got {_describe_type(value)} (expected an integer or a {{name, min, max}} mapping)"
    )


Dim = Annotated[int | Dimension, WrapValidator(_dimension)]


class TensorField(_Model):
    kind: Literal["tensor"]
    dtype: Literal["bool", "uint8", "int8", "int16", "int32", "int64", "float16", "float32", "float64"]
    shape: list[Dim]
    description: Description | None = None

    @model_validator(mode="after")
    def _unique_dimension_names(self) -> TensorField:
        seen: set[str] = set()
        problems: list[tuple[tuple[str | int, ...], str]] = []
        for index, dim in enumerate(self.shape):
            if isinstance(dim, Dimension):
                if dim.name in seen:
                    problems.append((("shape", index, "name"), f"dimension name '{dim.name}' is used twice"))
                seen.add(dim.name)
        if problems:
            raise ValidationError.from_exception_data("TensorField", _problem_details(problems))
        return self


class Column(_Model):
    type: Literal["bool", "int", "float", "str", "datetime", "date"]
    nullable: StrictBool
    minimum: Number | None = None
    maximum: Number | None = None
    enum: Annotated[list[str], Field(min_length=1)] | None = None
    description: Description | None = None

    @model_validator(mode="after")
    def _check(self) -> Column:
        problems: list[tuple[tuple[str | int, ...], str]] = []
        for key in ("minimum", "maximum"):
            value = getattr(self, key)
            if key in self.model_fields_set:
                if self.type not in ("int", "float"):
                    problems.append(((key,), f"'{key}' only applies to int and float columns"))
                elif value is None:
                    problems.append(((key,), f"'{key}' must be a number (leave it out for no bound)"))
                elif self.type == "int" and isinstance(value, float):
                    problems.append(((key,), f"'{key}' of an int column must be an integer"))
        if "enum" in self.model_fields_set:
            if self.type != "str":
                problems.append((("enum",), "'enum' only applies to str columns"))
            elif self.enum is None:
                problems.append((("enum",), "'enum' must be a list (leave it out for no restriction)"))
            elif len(set(self.enum)) != len(self.enum):
                problems.append((("enum",), "values must be unique"))
        if self.minimum is not None and self.maximum is not None and self.minimum > self.maximum:
            problems.append((("minimum",), f"is greater than maximum (expected at most {self.maximum})"))
        if problems:
            raise ValidationError.from_exception_data("Column", _problem_details(problems))
        return self


class TableField(_Model):
    kind: Literal["table"]
    columns: Annotated[dict[NonEmptyStr, Column], Field(min_length=1)]
    description: Description | None = None


class PythonField(_Model):
    model_config = ConfigDict(extra="forbid", populate_by_name=False, protected_namespaces=())
    kind: Literal["python"]
    schema_: Annotated[dict[str, Any], Field(alias="schema")]
    description: Description | None = None


IOField = TensorField | TableField | PythonField
_KINDS: dict[str, type[_Model]] = {"tensor": TensorField, "table": TableField, "python": PythonField}


def _by_kind(value: Any, handler: Any) -> Any:
    if isinstance(value, Mapping):
        cls = _KINDS.get(value.get("kind")) if isinstance(value.get("kind"), str) else None
        if cls is None:
            problem = (
                "field required"
                if "kind" not in value
                else f"invalid kind {value.get('kind')!r} (expected tensor, table or python)"
            )
            raise ValidationError.from_exception_data("IOField", _problem_details([(("kind",), problem)]))
        return cls.model_validate(value)
    return handler(value)


IOFieldDispatch = Annotated[IOField, WrapValidator(_by_kind)]


class IO(_Model):
    batched: StrictBool
    casting: Literal["safe", "exact"] = "safe"
    inputs: dict[Name, IOFieldDispatch]
    parameters: dict[Name, dict[str, Any]]
    outputs: dict[Name, IOFieldDispatch]


# --- examples -------------------------------------------------------------------------------


class Tolerance(_Model):
    atol: NonNegativeNumber
    rtol: NonNegativeNumber


class ExampleRequest(_Model):
    inputs: dict[str, Any]
    parameters: dict[str, Any]


class ExampleResponse(_Model):
    outputs: dict[str, Any]


class Example(_Model):
    name: Annotated[str, AfterValidator(_example_name)]
    request: ExampleRequest
    response: ExampleResponse | None
    tolerance: Tolerance


class Integrity(_Model):
    spec: Sha256
    code: dict[str, Sha256]


def is_file_ref(value: Any) -> bool:
    """An example value that is ``{file, sha256}``: a file in the workspace, not an inline value."""
    return isinstance(value, Mapping) and set(value) == {"file", "sha256"}


# --- the spec -------------------------------------------------------------------------------


class Spec(_Model):
    """A complete spec. ``integrity`` is checked separately (:mod:`servemi_spec.integrity`): import
    validates the spec before writing it, so it is optional here."""

    model_config = ConfigDict(extra="forbid", populate_by_name=False, protected_namespaces=())

    servemi_spec: str
    metadata: Metadata
    environment: Environment
    artifacts: dict[Name, Artifact]
    model: ModelSection
    defs: Annotated[dict[str, dict[str, Any]], Field(alias="$defs")]
    io: IO
    examples: Annotated[list[Example], Field(min_length=1)]
    integrity: Integrity | None = None

    @model_validator(mode="before")
    @classmethod
    def _version_first(cls, data: Any) -> Any:
        if isinstance(data, Mapping) and data.get("servemi_spec") != SPEC_VERSION:
            raise ValidationError.from_exception_data(
                "Spec", _problem_details([(("servemi_spec",), SPEC_VERSION_MESSAGE)])
            )
        return data

    @property
    def name(self) -> str:
        """The spec name: ``<metadata.name>-<environment.name>``, or ``<metadata.name>`` alone."""
        env = self.environment.name
        return f"{self.metadata.name}-{env}" if env else self.metadata.name

    @model_validator(mode="after")
    def _cross_checks(self) -> Spec:
        problems = _CrossChecks(self).run()
        if problems:
            raise ValidationError.from_exception_data("Spec", _problem_details(problems))
        return self


Loc = tuple[str | int, ...]


class _CrossChecks:
    """Everything that needs more than one part of the spec (references, defaults, examples)."""

    def __init__(self, spec: Spec) -> None:
        self.spec = spec
        self.problems: list[tuple[Loc, str]] = []

    def add(self, loc: Loc, message: str) -> None:
        self.problems.append((loc, message))

    def run(self) -> list[tuple[Loc, str]]:
        spec = self.spec
        self.check_io_sets()
        self.check_defs()
        self.check_schema_set("model", "inference_args", spec.model.inference_args)
        self.check_device()
        self.check_schema_set("io", "parameters", spec.io.parameters)
        for section in ("inputs", "outputs"):
            for name, field in getattr(spec.io, section).items():
                if isinstance(field, PythonField):
                    self.check_one(("io", section, name, "schema"), field.schema_, allow_default=False)
        self.check_bundled()
        if not self.problems:  # examples are checked against the IO schema, which must be sound first
            self.check_examples()
        return self.problems

    # structure ------------------------------------------------------------------------------

    def check_io_sets(self) -> None:
        if not self.spec.io.inputs:
            self.add(("io", "inputs"), "at least one input is required")
        if not self.spec.io.outputs:
            self.add(("io", "outputs"), "at least one output is required")

    def check_defs(self) -> None:
        found = pykind.check_defs(self.spec.defs)
        for problem in found:
            self.add(("$defs", *problem.path), problem.message)
        broken = {problem.path[0] for problem in found}
        for name, schema in self.spec.defs.items():
            if name not in broken:
                self.check_defaults(("$defs", name), schema)

    def check_one(self, loc: Loc, schema: Any, *, allow_default: bool) -> None:
        found = pykind.check_schema(schema, defs=self.spec.defs, allow_default=allow_default)
        for problem in found:
            self.add((*loc, *problem.path), problem.message)
        if not found:
            self.check_defaults(loc, schema)

    def check_schema_set(self, section: str, key: str, schemas: Mapping[str, Any]) -> None:
        for name, schema in schemas.items():
            self.check_one((section, key, name), schema, allow_default=True)

    def check_defaults(self, loc: Loc, schema: Any) -> None:
        """Every ``default`` in ``schema`` (itself, or a record property) must fit its own schema."""
        if not isinstance(schema, Mapping):
            return
        if "default" in schema:
            body = {key: value for key, value in schema.items() if key != "default"}
            for path, message in validate_json(schema["default"], body, defs=self.spec.defs):
                self.add((*loc, "default"), f"{message}" if not path else f"at {path}: {message}")
        for key in ("items", "additionalProperties"):
            if isinstance(schema.get(key), Mapping):
                self.check_defaults((*loc, key), schema[key])
        for key in ("anyOf", "prefixItems"):
            for index, member in enumerate(schema.get(key, []) if isinstance(schema.get(key), list) else []):
                self.check_defaults((*loc, key, index), member)
        if isinstance(schema.get("properties"), Mapping):
            for name, member in schema["properties"].items():
                self.check_defaults((*loc, "properties", name), member)

    def check_device(self) -> None:
        device = self.spec.model.inference_args.get("device")
        if device is None:
            return
        loc: Loc = ("model", "inference_args", "device")
        if device.get("type") != "string" or set(device) - {"type", "description"}:
            self.add(
                loc, "'device' is reserved: it must be {type: string} (ServeMI fills it from runtime config)"
            )

    def check_bundled(self) -> None:
        total = 0
        paths: dict[str, str] = {}
        for name, artifact in self.spec.artifacts.items():
            if isinstance(artifact, FileArtifact) and artifact.source == "bundled" and artifact.path:
                total += artifact.size
                if artifact.path in paths:
                    self.add(
                        ("artifacts", name, "path"),
                        f"'{artifact.path}' is also the path of artifact '{paths[artifact.path]}'",
                    )
                paths.setdefault(artifact.path, name)
        if total > BUNDLED_TOTAL_MAX:
            self.add(
                ("artifacts",),
                f"bundled files total {total} bytes "
                f"(expected at most {BUNDLED_TOTAL_MAX // 2**20} MiB in all)",
            )

    # examples -------------------------------------------------------------------------------

    def check_examples(self) -> None:
        spec = self.spec
        seen: dict[str, int] = {}
        required_params = {name for name, schema in spec.io.parameters.items() if "default" not in schema}
        for index, example in enumerate(spec.examples):
            base: Loc = ("examples", index)
            if example.name in seen:
                self.add(
                    (*base, "name"),
                    f"example name '{example.name}' is also used by example {seen[example.name]}",
                )
            seen.setdefault(example.name, index)

            inputs = example.request.inputs
            for name in spec.io.inputs:
                if name not in inputs:
                    self.add(
                        (*base, "request", "inputs"),
                        f"missing input '{name}' (expected a value for every input)",
                    )
            for name, value in inputs.items():
                loc = (*base, "request", "inputs", name)
                if name not in spec.io.inputs:
                    self.add(loc, f"unknown input (expected one of {', '.join(spec.io.inputs)})")
                else:
                    self.check_value(loc, value, spec.io.inputs[name])

            params = example.request.parameters
            for name in sorted(required_params - set(params)):
                self.add((*base, "request", "parameters"), f"missing parameter '{name}' (it has no default)")
            for name, value in params.items():
                loc = (*base, "request", "parameters", name)
                if name not in spec.io.parameters:
                    self.add(
                        loc, f"unknown parameter (expected one of {', '.join(spec.io.parameters) or 'none'})"
                    )
                else:
                    schema = export.parameter_schema(spec.io.parameters[name])
                    for path, message in validate_json(value, schema, defs=spec.defs, path=""):
                        self.add((*loc, *_split(path)), message)

            if example.response is not None:
                outputs = example.response.outputs
                for name in spec.io.outputs:
                    if name not in outputs:
                        self.add(
                            (*base, "response", "outputs"),
                            f"missing output '{name}' (expected a value for every output)",
                        )
                for name, value in outputs.items():
                    loc = (*base, "response", "outputs", name)
                    if name not in spec.io.outputs:
                        self.add(loc, f"unknown output (expected one of {', '.join(spec.io.outputs)})")
                    else:
                        self.check_value(loc, value, spec.io.outputs[name])

    def check_value(self, loc: Loc, value: Any, field: IOField) -> None:
        if is_file_ref(value):
            self.check_file_ref(loc, value, field)
            return
        schema = export.field_schema(field, batch=False)
        for path, message in validate_json(value, schema, defs=self.spec.defs):
            self.add((*loc, *_split(path)), message)
        if isinstance(field, TensorField):
            for message in export.check_tensor_value(value, field):
                self.add(loc, message)

    def check_file_ref(self, loc: Loc, value: Mapping[str, Any], field: IOField) -> None:
        file, digest = value["file"], value["sha256"]
        suffixes = {
            TensorField: TENSOR_FILE_SUFFIXES,
            TableField: TABLE_FILE_SUFFIXES,
            PythonField: PYTHON_FILE_SUFFIXES,
        }[type(field)]
        if not isinstance(file, str):
            self.add((*loc, "file"), "must be a string")
            return
        try:
            relative_posix_path(file)
        except ValueError as error:
            self.add((*loc, "file"), str(error))
            return
        if not file.startswith("examples/"):
            self.add((*loc, "file"), "an example file lives under examples/")
        if not file.endswith(suffixes):
            self.add((*loc, "file"), f"a {field.kind} example file ends in {' or '.join(suffixes)}")
        if not isinstance(digest, str) or not SHA256.match(digest):
            self.add((*loc, "sha256"), "must be 64 lowercase hex characters")


def _split(path: str) -> tuple[str | int, ...]:
    """``a.b[0].c`` -> ``("a", "b", 0, "c")``."""
    parts: list[str | int] = []
    token = ""
    index = 0
    while index < len(path):
        char = path[index]
        if char == ".":
            if token:
                parts.append(token)
            token = ""
        elif char == "[":
            if token:
                parts.append(token)
            token = ""
            end = path.index("]", index)
            parts.append(int(path[index + 1 : end]))
            index = end
        else:
            token += char
        index += 1
    if token:
        parts.append(token)
    return tuple(parts)


__all__ = [
    "BUNDLED_FILE_MAX",
    "BUNDLED_TOTAL_MAX",
    "COLUMN_TYPES",
    "DEVICE_CLASSES",
    "DTYPES",
    "INDEX_TABLE",
    "SPEC_VERSION",
    "SPEC_VERSION_MESSAGE",
    "SUPPORTED_PYTHONS",
    "Author",
    "Column",
    "Dimension",
    "Environment",
    "Example",
    "FileArtifact",
    "Group",
    "GroupFile",
    "IO",
    "Integrity",
    "IOField",
    "Metadata",
    "ModelCode",
    "ModelSection",
    "PythonField",
    "Spec",
    "System",
    "TableField",
    "TensorField",
    "Tolerance",
    "Choice",
    "check_dependency",
    "check_target_python",
    "default_target_python",
    "python_versions_admitted",
    "check_python_specifier",
    "classify_source",
    "is_development_source",
    "is_file_ref",
]


# --- choices from the spec ---------------------------------------------------------------------


class Choice:
    """A package-config field type whose value is picked from what the spec declares (R-FUNC-CFG-005).

    ``Annotated[str, Choice(check)]``: ``check(spec, value)`` returns the value or raises
    ``ValueError`` naming the spec's range. The spec comes in the validation context:
    ``Model.model_validate(data, context={"spec": spec})``.
    """

    def __init__(self, check: Any) -> None:
        self.check = check

    def __get_pydantic_core_schema__(self, source: Any, handler: Any) -> Any:
        from pydantic_core import core_schema

        def validate(value: Any, info: Any) -> Any:
            spec = (info.context or {}).get("spec")
            if spec is None:
                raise ValueError(
                    "can only be checked against its spec (validate with context={'spec': spec})"
                )
            return self.check(spec, value)

        return core_schema.with_info_after_validator_function(validate, handler(source))


def minor_admitted(specifier: SpecifierSet, minor: str) -> bool:
    """Whether ``specifier`` admits any release of ``minor`` (``"3.12"``): patches 0 to 99, or a late one."""
    return any(specifier.contains(f"{minor}.{patch}", prereleases=True) for patch in [*range(100), 999])


def lowest_patch_admitted(specifier: SpecifierSet, minor: str) -> str:
    """The lowest release of ``minor`` the specifier admits (``3.12.4`` for ``>=3.12.4``)."""
    return next(
        f"{minor}.{p}" for p in [*range(100), 999] if specifier.contains(f"{minor}.{p}", prereleases=True)
    )


def python_versions_admitted(spec: Spec) -> list[str]:
    """The supported CPython minor versions the spec's ``environment.python`` admits, oldest first."""
    specifier = SpecifierSet(spec.environment.python)
    return [version for version in SUPPORTED_PYTHONS if minor_admitted(specifier, version)]


def check_target_python(spec: Spec, value: str) -> str:
    """``target.python``: a supported CPython minor version (``"3.12"``) inside the spec's range."""
    if value not in SUPPORTED_PYTHONS:
        raise ValueError(
            f"{value!r} is not a supported Python minor version; the spec's environment.python "
            f"'{spec.environment.python}' admits {', '.join(python_versions_admitted(spec))}"
        )
    if value not in python_versions_admitted(spec):
        raise ValueError(
            f"Python {value} is outside the spec's environment.python '{spec.environment.python}' "
            f"(expected one of {', '.join(python_versions_admitted(spec))})"
        )
    return value


def default_target_python(spec: Spec) -> str:
    """The newest supported CPython the spec's range admits."""
    return python_versions_admitted(spec)[-1]
