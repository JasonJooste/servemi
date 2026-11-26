"""The one pydantic-settings source of every ServeMI settings class (MVP-D-025).

pydantic-settings' own env and CLI sources are not used: the level loader (``yamlconf``) reads every
level, merges them by the one rule and knows where each value came from. A settings class is built
inside :func:`using`, and its only source hands over the merged data.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from pydantic.fields import FieldInfo
from pydantic_settings import BaseSettings, PydanticBaseSettingsSource

_MERGED: ContextVar[dict[str, Any] | None] = ContextVar("servemi_merged_levels", default=None)


@contextmanager
def using(data: dict[str, Any]) -> Iterator[None]:
    """Build settings classes in this block from ``data``, the merged levels."""
    token = _MERGED.set(data)
    try:
        yield
    finally:
        _MERGED.reset(token)


class LevelSource(PydanticBaseSettingsSource):
    """Hands over the merged levels of the current :func:`using` block (nothing outside one)."""

    def get_field_value(self, field: FieldInfo, field_name: str) -> tuple[Any, str, bool]:
        return None, field_name, False

    def __call__(self) -> dict[str, Any]:
        return dict(_MERGED.get() or {})


def level_sources(
    settings_cls: type[BaseSettings], init_settings: PydanticBaseSettingsSource
) -> tuple[PydanticBaseSettingsSource, ...]:
    """What ``settings_customise_sources`` returns: init values first, then the levels."""
    return (init_settings, LevelSource(settings_cls))
