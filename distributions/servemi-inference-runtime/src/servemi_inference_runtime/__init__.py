"""What every generated ServeMI Python package imports at run time (R-FUNC-PKG-002).

The public names are what generated code uses: the wrapper's base class and the facts it carries
(:class:`Wrapper`, :class:`PackageInfo`), the settings base class, the wire adapters of the IO
models, and the helpers a generated ``predict`` strings together. The command line is
:func:`servemi_inference_runtime.cli.main`.
"""

from servemi_inference_runtime.config import PackageSettings
from servemi_inference_runtime.predict import (
    check_type,
    first_of_batch,
    join_items,
    parameters_or_default,
    require_items,
    single_as_batch,
    split_batch,
)
from servemi_inference_runtime.testing import TestReport
from servemi_inference_runtime.wire import Base64Bytes
from servemi_inference_runtime.wire_table import WireTable
from servemi_inference_runtime.wire_tensor import Dim, WireTensor
from servemi_inference_runtime.wrapper import PackageInfo, Wrapper

__all__ = [
    "Base64Bytes",
    "Dim",
    "PackageInfo",
    "PackageSettings",
    "TestReport",
    "WireTable",
    "WireTensor",
    "Wrapper",
    "check_type",
    "first_of_batch",
    "join_items",
    "parameters_or_default",
    "require_items",
    "single_as_batch",
    "split_batch",
]
