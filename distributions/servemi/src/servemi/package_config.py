"""The package config schemas (MVP-V-003): how one package is produced, never what the model is.

One class per packager, each extending the one above it: ``RestConfig(DebConfig(PythonConfig))``.
They live here, not in the packagers, so that ServeMI can check any package-config path (a flag, an
environment variable, a file) without the packager being installed. A config is validated with its
spec: ``Config.model_validate(data, context={"spec": spec})``, because ``target.python`` is a
:class:`~servemi_spec.Choice` (R-FUNC-CFG-005): it can only pick what the spec declares.

The config never repeats a spec path (R-FUNC-CFG-005): the target environment is called ``target``,
not ``environment``, and the only name both documents share is their own ``integrity`` block.
"""

from __future__ import annotations

import posixpath
import re
from typing import Annotated, Literal
from urllib.parse import urlparse

from packaging.version import InvalidVersion, Version
from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints, model_validator
from pydantic_core import InitErrorDetails, PydanticCustomError

from servemi_spec import Choice, check_target_python
from servemi_spec.names import METADATA_NAME_MAX, SHA256, check_kebab_name

__all__ = [
    "PACKAGE_CONFIG_MODELS",
    "DebConfig",
    "PackageConfig",
    "PythonConfig",
    "RestConfig",
    "derive_env_prefix",
]

ENV_PREFIX = re.compile(r"^[A-Z][A-Z0-9]*(_[A-Z0-9]+)*$")
MAINTAINER = re.compile(r"^[^<>@\s][^<>]* <[^<>@\s]+@[^<>@\s]+>$")
# The spec name is "<metadata.name>-<environment.name>": at most 64 + 1 + 16 characters.
PACKAGE_NAME_MAX = METADATA_NAME_MAX + 1 + 16


def derive_env_prefix(name: str) -> str:
    """``knn-model-v2`` -> ``KNN_MODEL_V2``: uppercase, every run of other characters one ``_``."""
    return re.sub(r"[^A-Z0-9]+", "_", name.upper()).strip("_")


def _problems(title: str, problems: list[tuple[tuple[str | int, ...], str]]) -> Exception:
    from pydantic import ValidationError

    return ValidationError.from_exception_data(
        title,
        [
            InitErrorDetails(
                type=PydanticCustomError("config_problem", "{message}", {"message": text}),
                loc=loc,
                input=None,
            )
            for loc, text in problems
        ],
    )


def _env_prefix(value: str) -> str:
    if not ENV_PREFIX.match(value):
        raise ValueError(
            f"{value!r} is not an environment prefix: capital letters, digits and single underscores, "
            "starting with a letter, with no '__' (expected e.g. KNN_MODEL_V2)"
        )
    if value == "SERVEMI":
        raise ValueError("'SERVEMI' is ServeMI's own prefix: choose another (a model called 'servemi')")
    return value


def _package_name(value: str) -> str:
    return check_kebab_name(value, PACKAGE_NAME_MAX)


def _version(value: str) -> str:
    try:
        Version(value)
    except InvalidVersion:
        raise ValueError(f"{value!r} is not a PEP 440 version") from None
    return value


def _sha256(value: str) -> str:
    if not SHA256.match(value):
        raise ValueError(f"{value!r} is not a sha256 (expected 64 lowercase hex characters)")
    return value


def _archive(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme not in ("file", "https") or not (parsed.path or parsed.hostname):
        raise ValueError(f"{value!r} must be a file:// or https:// URL")
    return value


def _install_root(value: str) -> str:
    if (
        not value.startswith("/")
        or posixpath.normpath(value) != value.rstrip("/")
        or ".." in value.split("/")
    ):
        raise ValueError(f"{value!r} must be a normalised absolute path (expected e.g. /opt/knn-model)")
    if value == "/":
        raise ValueError("the install root can't be /")
    return value.rstrip("/")


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", protected_namespaces=())


class PackageSection(_Model):
    name: Annotated[str, AfterValidator(_package_name)]
    version: Annotated[str, AfterValidator(_version)]
    env_prefix: Annotated[str, AfterValidator(_env_prefix)]


class TargetSection(_Model):
    python: Annotated[str, Choice(check_target_python)]


class ConfigIntegrity(_Model):
    package_config: Annotated[str, AfterValidator(_sha256)]


class PythonConfig(_Model):
    """The Python packager's config; every other packager's config extends it."""

    packager: Literal["python"]
    package: PackageSection
    target: TargetSection
    archive: Annotated[str, AfterValidator(_archive)]
    integrity: ConfigIntegrity | None = None


def _index_url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme not in ("https", "file") or not (parsed.hostname or parsed.path):
        raise ValueError(f"{value!r} must be an https:// or file:// URL of a PEP 503 index")
    return value


def _wheels_url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme != "file" or not parsed.path:
        raise ValueError(f"{value!r} must be a file:// URL of a directory of wheels")
    return value


class PackageSource(_Model):
    """Where the deb's postinst gets the wheel: a PEP 503 index or a directory of wheels (one key)."""

    index: Annotated[str, AfterValidator(_index_url)] | None = None
    wheels: Annotated[str, AfterValidator(_wheels_url)] | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> PackageSource:
        given = [
            name for name in ("index", "wheels") if name in self.model_fields_set and getattr(self, name)
        ]
        if len(given) != 1:
            raise _problems("PackageSource", [((), "needs exactly one of 'index' and 'wheels'")])
        return self


class DebSection(_Model):
    release: Literal["noble"]
    arch: Literal["amd64"]
    install_root: Annotated[str, AfterValidator(_install_root)]
    maintainer: Annotated[str, StringConstraints(pattern=MAINTAINER.pattern)]
    package_source: PackageSource


class DebConfig(PythonConfig):
    packager: Literal["deb"]  # type: ignore[assignment]
    deb: DebSection


def _rest_name(value: str) -> str:
    return check_kebab_name(value, PACKAGE_NAME_MAX + len("-rest"))


class RestSection(_Model):
    name: Annotated[str, AfterValidator(_rest_name)]
    env_prefix: Annotated[str, AfterValidator(_env_prefix)]


class RestConfig(DebConfig):
    packager: Literal["rest"]  # type: ignore[assignment]
    rest: RestSection


PackageConfig = PythonConfig
PACKAGE_CONFIG_MODELS: dict[str, type[PythonConfig]] = {
    "python": PythonConfig,
    "deb": DebConfig,
    "rest": RestConfig,
}
