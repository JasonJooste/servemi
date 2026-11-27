"""Building a document from its levels: merge, then validate once (R-FUNC-IMP-010, R-FUNC-IMP-011).

The spec builder is a pydantic-settings class (MVP-D-025): ``SpecBuilder`` is a :class:`Spec` whose
only source is the merged levels, so validation is the spec's own and the builder's result is a
``Spec`` like any other.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from pydantic import ValidationError
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

from servemi.config.source import level_sources, using
from servemi.errors import ServemiError
from servemi_spec import Spec
from servemi_spec._runtime.yamlconf import Level, LevelError, Merged, merge_levels
from servemi_spec.errors import format_errors

__all__ = ["SpecBuilder", "build_spec", "merge"]


class SpecBuilder(Spec, BaseSettings):
    """The spec, built from the merged levels of an import."""

    model_config = SettingsConfigDict(
        extra="forbid", populate_by_name=False, protected_namespaces=(), validate_default=False
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return level_sources(settings_cls, init_settings)


def merge(levels: Sequence[Level]) -> Merged:
    try:
        return merge_levels(levels)
    except LevelError as error:
        raise ServemiError(error.errors) from None


def build_spec_checked(
    data: dict[str, Any],
) -> tuple[Spec | None, list[tuple[tuple[str | int, ...], str, str]]]:
    """Validate merged spec data. Returns the spec, or None and every problem at once as
    ``(location, pydantic error type, message)``, each message naming its field (R-INT-004)."""
    try:
        with using(data):
            built = SpecBuilder()
    except ValidationError as error:
        lines = format_errors(error)
        return None, [
            (tuple(item["loc"]), item["type"], line) for item, line in zip(error.errors(), lines, strict=True)
        ]
    return Spec.model_validate(built.model_dump(by_alias=True, exclude_unset=True)), []


def build_spec(data: dict[str, Any]) -> Spec:
    """Validate merged spec data; every problem at once, each naming its field (R-INT-004)."""
    spec, problems = build_spec_checked(data)
    if spec is None:
        raise ServemiError([line for _, _, line in problems])
    return spec
