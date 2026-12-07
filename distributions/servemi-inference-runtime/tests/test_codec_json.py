from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from servemi_inference_runtime import codec_json


class Row(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str
    class_: int = Field(alias="class")


def test_round_trip_uses_aliases():
    row = codec_json.decode(b'{"label": "a", "class": 3}', Row)
    assert row.class_ == 3
    assert codec_json.encode(row) == b'{"label":"a","class":3}'


def test_media_type():
    assert codec_json.MEDIA_TYPE == "application/json"
