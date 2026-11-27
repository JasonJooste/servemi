"""Writes the reference MLflow models next to this file (MVP-D-016).

Run with a pinned MLflow; the outputs are committed, so this only needs running to change them::

    uv run --no-project --python 3.12 --with mlflow-skinny==3.1.4 --with scikit-learn==1.7.0 \
        --with pandas --with numpy --with cloudpickle python tests/reference/mlflow/make.py
"""

from __future__ import annotations

import shutil
from pathlib import Path

import mlflow.pyfunc
import numpy as np
import pandas as pd
from mlflow.models import ModelSignature
from mlflow.types import ColSpec, ParamSchema, ParamSpec, Schema, TensorSpec
from sklearn.linear_model import LinearRegression

HERE = Path(__file__).parent


class Scaler(mlflow.pyfunc.PythonModel):
    """Named tensor inputs, a parameter and a bare tensor output."""

    def predict(self, context, model_input, params=None):
        factor = float((params or {}).get("factor", 1.0))
        return (np.asarray(model_input["left"]) + np.asarray(model_input["right"])) * factor


def tensor() -> None:
    target = HERE / "ref-mlflow-tensor"
    shutil.rmtree(target, ignore_errors=True)
    signature = ModelSignature(
        inputs=Schema(
            [
                TensorSpec(np.dtype("float32"), (-1, 3), "left"),
                TensorSpec(np.dtype("float32"), (-1, 3), "right"),
            ]
        ),
        outputs=Schema([TensorSpec(np.dtype("float32"), (-1, 3))]),
        params=ParamSchema([ParamSpec("factor", "double", 1.0)]),
    )
    mlflow.pyfunc.save_model(
        str(target), python_model=Scaler(), signature=signature, pip_requirements=["numpy>=1.26"]
    )


def sklearn() -> None:
    import mlflow.sklearn

    target = HERE / "ref-mlflow-sklearn"
    shutil.rmtree(target, ignore_errors=True)
    frame = pd.DataFrame({"area": [50.0, 80.0, 120.0, 200.0], "rooms": [2, 3, 4, 6]})
    price = pd.Series([100.0, 160.0, 240.0, 400.0])
    model = LinearRegression().fit(frame, price)
    signature = ModelSignature(
        inputs=Schema([ColSpec("double", "area"), ColSpec("long", "rooms")]),
        outputs=Schema([ColSpec("double")]),
    )
    mlflow.sklearn.save_model(
        model, str(target), signature=signature, pip_requirements=["scikit-learn>=1.5", "pandas>=2.1"]
    )


if __name__ == "__main__":
    tensor()
    sklearn()
