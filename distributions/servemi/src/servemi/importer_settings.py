"""The importers' settings (MVP-D-012), set in an ``importer:`` section, with
``SERVEMI__IMPORTER__<SETTING>`` or ``--importer.<setting>``.

They live here, not in the importers, so that every command can check ``SERVEMI__IMPORTER__…``
variables (R-FUNC-CFG-008) whichever importers are installed; the importer that runs then rejects
a setting it doesn't have (MVP-D-029).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["IMPORTER_SETTINGS", "ImporterDocument", "MlflowImporterSettings", "PythonImporterSettings"]


class _Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PythonImporterSettings(_Settings):
    """The pure-Python importer (MVP-D-010)."""

    entry: str | None = Field(None, description="The user's class, `module:Class`.")
    extract_io: bool = Field(True, description="Read the IO from the code's annotations.")
    return_form: Literal["model", "value", "dict"] | None = Field(
        None, description="What `predict` returns, when its annotation isn't read."
    )


class MlflowImporterSettings(_Settings):
    """The MLflow importer (MVP-D-011)."""

    output_form: Literal["dataframe", "series", "ndarray", "records", "list", "dict", "scalar", "unknown"] = (
        Field("unknown", description="What the pyfunc model's `predict` returns.")
    )


IMPORTER_SETTINGS: dict[str, type[_Settings]] = {
    "python": PythonImporterSettings,
    "mlflow": MlflowImporterSettings,
}


class ImporterDocument(BaseModel):
    """The ``importer:`` section, as levels see it: any importer's settings."""

    model_config = ConfigDict(extra="forbid")
    importer: PythonImporterSettings | MlflowImporterSettings
