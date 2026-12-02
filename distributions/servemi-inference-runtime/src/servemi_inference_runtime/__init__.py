"""What every generated ServeMI Python package imports at run time (R-FUNC-PKG-002).

A generated package's ``Model`` and ``cli.py`` are written out in the package and call these
functions by name (MVP-D-054, MVP-D-055): the steps of building and running a model
(:mod:`.model`), the batching helpers (:mod:`.predict`), the command-line helpers (:mod:`.cli`),
serve sessions (:mod:`.serve`) and the example runner (:mod:`.testing`). The settings base class
and the IO field types are imported by the generated ``_settings.py`` and ``_schema.py``.
"""

from servemi_inference_runtime.config import PackageSettings
from servemi_inference_runtime.model import (
    check_artifacts,
    config_from,
    fetch_artifacts,
    loading_model,
    metadata,
    model_errors,
    outputs_from,
    version_text,
)
from servemi_inference_runtime.predict import (
    check_type,
    first_of_batch,
    join_items,
    parameters_or_default,
    require_items,
    run_json,
    single_as_batch,
    split_batch,
)
from servemi_inference_runtime.serve import serve_stdio
from servemi_inference_runtime.testing import TestReport, run_examples
from servemi_inference_runtime.wire import Base64Bytes
from servemi_inference_runtime.wire_table import WireTable
from servemi_inference_runtime.wire_tensor import Dim, WireTensor

__all__ = [
    "Base64Bytes",
    "Dim",
    "PackageSettings",
    "TestReport",
    "WireTable",
    "WireTensor",
    "check_artifacts",
    "check_type",
    "config_from",
    "fetch_artifacts",
    "first_of_batch",
    "join_items",
    "loading_model",
    "metadata",
    "model_errors",
    "outputs_from",
    "parameters_or_default",
    "require_items",
    "run_examples",
    "run_json",
    "serve_stdio",
    "single_as_batch",
    "split_batch",
    "version_text",
]
