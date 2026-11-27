# SPDX-License-Identifier: MIT-0
"""The JSON codec: requests and responses are the models' own JSON (MVP-V-004, MVP-D-015).

The generated models carry the wire form themselves, so decoding is ``model_validate_json`` and
encoding is the model's JSON form, with a float that isn't finite written as the text ``"NaN"``,
``"Infinity"`` or ``"-Infinity"`` (MVP-V-012). This file imports only pydantic.
"""

from __future__ import annotations

import json
import math
from typing import Any, TypeVar

from pydantic import BaseModel

M = TypeVar("M", bound=BaseModel)

MEDIA_TYPE = "application/json"


def decode(data: bytes | str, model: type[M]) -> M:
    return model.model_validate_json(data)


def _finite(value: Any) -> Any:
    if isinstance(value, float):
        if math.isnan(value):
            return "NaN"
        if math.isinf(value):
            return "Infinity" if value > 0 else "-Infinity"
        return value
    if isinstance(value, dict):
        return {key: _finite(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_finite(item) for item in value]
    return value


def encode(value: BaseModel) -> bytes:
    document = _finite(value.model_dump(mode="json", by_alias=True))
    return json.dumps(document, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
