"""The importers' config (MVP-D-012), set in an ``importer:`` section, with
``SERVEMI__IMPORTER__<SETTING>`` or ``--importer.<setting>``.

They live here, not in the importers, so that every command can check ``SERVEMI__IMPORTER__…``
variables (R-FUNC-CFG-008) whichever importers are installed. ``servemi import <source>`` takes
only that importer's config, from every level, and rejects another importer's (MVP-D-029).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, create_model

__all__ = [
    "IMPORTER_CONFIG",
    "ImporterDocument",
    "MlflowImporterConfig",
    "PythonImporterConfig",
    "importer_document_model",
    "importer_of",
]


class _Config(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PythonImporterConfig(_Config):
    """The pure-Python importer (MVP-D-010)."""

    entry: str | None = Field(None, description="The user's class, `module:Class`.")
    extract_io: bool = Field(True, description="Read the IO from the code's annotations.")
    return_form: Literal["model", "value", "dict"] | None = Field(
        None, description="What `predict` returns, when its annotation isn't read."
    )
    venv: str | None = Field(
        None,
        description="A virtual environment of the model (default: `.venv` or `venv` in its directory): its "
        "Python version and installed packages are suggested as `environment.python` and "
        "`environment.dependencies`.",
    )


class MlflowImporterConfig(_Config):
    """The MLflow importer (MVP-D-011)."""

    output_form: Literal["dataframe", "series", "ndarray", "records", "list", "dict", "scalar", "unknown"] = (
        Field("unknown", description="What the pyfunc model's `predict` returns.")
    )


IMPORTER_CONFIG: dict[str, type[_Config]] = {
    "python": PythonImporterConfig,
    "mlflow": MlflowImporterConfig,
}


def importer_document_model(source: str | None) -> type[BaseModel] | None:
    """The ``importer:`` section of one importer, or None when ``source`` isn't one."""
    config = IMPORTER_CONFIG.get(source or "")
    if config is None:
        return None
    return _DOCUMENTS.setdefault(
        source or "",
        create_model(  # type: ignore[call-overload]
            f"{config.__name__}Document", __config__=ConfigDict(extra="forbid"), importer=(config, ...)
        ),
    )


def importer_of(path: tuple[str | int, ...]) -> list[str]:
    """The importers that have the setting at ``path`` (``("importer", "output_form")``)."""
    if len(path) < 2 or path[0] != "importer":
        return []
    return [name for name, model in IMPORTER_CONFIG.items() if path[1] in model.model_fields]


_DOCUMENTS: dict[str, type[BaseModel]] = {}


class ImporterDocument(BaseModel):
    """The ``importer:`` section, as levels see it: any importer's config."""

    model_config = ConfigDict(extra="forbid")
    importer: PythonImporterConfig | MlflowImporterConfig
