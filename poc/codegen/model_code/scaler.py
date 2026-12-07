"""The user's model: plain Python, knows nothing about ServeMI."""

import numpy as np


class Scaler:
    def __init__(self, artifact_paths, inference_args):
        pass

    def predict(self, features: np.ndarray, factor: float = 2.0) -> dict:
        return {"scaled": features * np.float32(factor), "largest": int(np.argmax(features))}
