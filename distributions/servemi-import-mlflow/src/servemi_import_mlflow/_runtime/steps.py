# SPDX-License-Identifier: MIT-0
"""The steps module of an MLflow model (MVP-D-011): pyfunc in, ServeMI's inputs and outputs out.

The importer writes this file into the model's ``code/`` as ``_servemi_steps.py``, replacing the
``CONFIG`` line below with what the spec and the signature say. Nothing else is specific to a model.
"""

from __future__ import annotations

import logging
from typing import Any

CONFIG: dict[str, Any] = {}  # replaced by the importer

log = logging.getLogger("servemi")
_announced = False


def load(artifact_paths: Any, inference_args: Any) -> Any:
    import mlflow.pyfunc

    return mlflow.pyfunc.load_model(str(artifact_paths.mlflow_model)).predict


def preprocess(inputs: Any, parameters: Any) -> tuple[tuple[Any, ...], dict[str, Any]]:
    form = CONFIG["inputs_form"]
    names = CONFIG["input_names"]
    if form == "named-tensors":
        data: Any = {CONFIG["input_map"][name]: getattr(inputs, name) for name in names}
    elif form == "unnamed-column":
        import pandas as pd

        data = pd.Series(list(getattr(inputs, names[0])))
    else:  # unnamed-tensor, table
        data = getattr(inputs, names[0])
    kwargs: dict[str, Any] = {}
    if CONFIG["parameters"]:
        kwargs["params"] = {
            given: getattr(parameters, name) for name, given in CONFIG["parameters"].items()
        }
    return (data,), kwargs


def observed_form(raw: Any) -> str:
    """The form of what ``predict`` returned, in the order of MVP-D-011."""
    import numpy as np
    import pandas as pd

    if isinstance(raw, pd.DataFrame):
        return "dataframe"
    if isinstance(raw, pd.Series):
        return "series"
    if isinstance(raw, np.ndarray) and raw.ndim > 0:
        return "ndarray"
    if isinstance(raw, (np.generic, int, float, bool)) or (
        isinstance(raw, np.ndarray) and raw.ndim == 0
    ):
        return "scalar"
    if isinstance(raw, dict):
        return "dict"
    if isinstance(raw, list):
        return "records" if raw and all(isinstance(item, dict) for item in raw) else "list"
    return type(raw).__name__


def _column(raw: Any, form: str, name: str | None, single: bool) -> Any:
    """One output's values from what ``predict`` returned."""
    import numpy as np

    if form == "dict":
        if name is not None and name in raw:
            return raw[name]
        if single and len(raw) == 1:
            return next(iter(raw.values()))
        raise ValueError(f"the returned dict has no column {name!r}")
    if form == "dataframe":
        if name is not None and name in raw.columns:
            return raw[name].to_numpy()
        if single and raw.shape[1] == 1:
            return raw.iloc[:, 0].to_numpy()
        raise ValueError(f"the returned dataframe has no column {name!r}")
    if form == "series":
        return raw.to_numpy()
    if form == "scalar":
        return np.asarray([raw])
    if form in ("ndarray", "list"):
        return raw
    raise ValueError(f"a {form} can't give the output {name!r}")


def _convert(value: Any, output: dict[str, Any]) -> Any:
    import numpy as np
    import pandas as pd

    kind = output["kind"]
    if kind == "tensor":
        return np.asarray(value).astype(output["dtype"])
    if kind == "python":
        return value.tolist() if hasattr(value, "tolist") else list(value)
    return value if isinstance(value, pd.DataFrame) else pd.DataFrame(value)


def postprocess(raw: Any) -> dict[str, Any]:
    global _announced
    import pandas as pd

    observed = observed_form(raw)
    expected = CONFIG["output_form"]
    if expected != "unknown" and observed != expected:
        raise TypeError(f"MLflow model returned {observed}, expected {expected} (output_form)")
    if expected == "unknown" and not _announced:
        _announced = True
        log.warning(
            f"MLflow output form is unknown; observed '{observed}'; "
            f"set output_form: {observed} to pin it"
        )
    outputs = CONFIG["outputs"]
    if len(outputs) == 1:
        ((name, output),) = outputs.items()
        if output["kind"] == "table":
            if observed not in ("dataframe", "records", "dict"):
                raise TypeError(
                    f"MLflow model returned {observed}, which can't be the table '{name}'"
                )
            return {name: _convert(pd.DataFrame(raw), output)}
        return {name: _convert(_column(raw, observed, output["mlflow"], True), output)}
    if observed not in ("dict", "dataframe"):
        raise TypeError(
            f"MLflow model returned {observed}, "
            "but the model has several outputs (dict or dataframe)"
        )
    return {
        name: _convert(_column(raw, observed, output["mlflow"] or name, False), output)
        for name, output in outputs.items()
    }
