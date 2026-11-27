# SPDX-License-Identifier: MIT-0
"""The JSON codec: requests and responses are the models' own JSON (MVP-V-004, MVP-D-015).

The generated models carry the wire form themselves, so decoding is ``model_validate_json`` and
encoding is ``model_dump_json(by_alias=True)``. This file imports only pydantic.
"""

from __future__ import annotations

from typing import TypeVar

from pydantic import BaseModel

M = TypeVar("M", bound=BaseModel)

MEDIA_TYPE = "application/json"


def decode(data: bytes | str, model: type[M]) -> M:
    return model.model_validate_json(data)


def encode(value: BaseModel) -> bytes:
    return value.model_dump_json(by_alias=True).encode("utf-8")
