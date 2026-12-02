"""The wire format's shared parts (MVP-V-012): errors with their codes, and JSON text.

Every failure a request can have is a :class:`WireError`; its ``code`` and ``exit_code`` are the
ones R-INT-021 documents. A non-finite float is written as the text ``"NaN"``, ``"Infinity"`` or
``"-Infinity"``, so the documents stay valid JSON.
"""

import json
import math
import re
from collections.abc import Iterable, Mapping
from typing import Annotated, Any

from pydantic import ValidationError, WithJsonSchema

__all__ = [
    "Base64Bytes",
    "WireBytes",
    "EnvironmentFailure",
    "InternalFailure",
    "InvalidInput",
    "ModelFailure",
    "WireError",
    "dumps",
    "error_document",
    "errors_from_validation",
    "format_loc",
    "loads",
    "to_jsonable",
]

NON_FINITE = {"NaN": math.nan, "Infinity": math.inf, "-Infinity": -math.inf}


class WireError(Exception):
    """A failure with a code of the wire format, an exit code and the list of field errors."""

    code = "internal_error"
    exit_code = 1
    http_status = 500

    def __init__(self, message: str, errors: Iterable[Mapping[str, str]] = ()) -> None:
        super().__init__(message)
        self.message = message
        self.errors = [dict(item) for item in errors]


class InvalidInput(WireError):
    code = "invalid_input"
    exit_code = 2
    http_status = 422


class ModelFailure(WireError):
    code = "model_error"
    exit_code = 3
    http_status = 500


class EnvironmentFailure(WireError):
    code = "environment_error"
    exit_code = 4
    http_status = 503


class InternalFailure(WireError):
    pass


def format_loc(loc: Iterable[str | int]) -> str:
    """``("inputs", "features", 0)`` -> ``inputs.features[0]``."""
    out = ""
    for part in loc:
        if isinstance(part, int):
            out += f"[{part}]"
        else:
            out += f".{part}" if out else str(part)
    return out


_PREFIXES = ("Value error, ", "Assertion failed, ")


def errors_from_validation(error: ValidationError, prefix: Iterable[str | int] = ()) -> list[dict[str, str]]:
    """pydantic's errors as ``{"path", "message"}``; a validator can add a sub-path with
    ``ctx["subpath"]`` (``shape[0]``), which is appended to the field's path."""
    found: list[dict[str, str]] = []
    for item in error.errors(include_url=False):
        path = format_loc([*prefix, *item["loc"]])
        message = item["msg"]
        for text in _PREFIXES:
            message = message.removeprefix(text)
        sub = (item.get("ctx") or {}).get("subpath")
        if sub:
            path = f"{path}.{sub}" if path else str(sub)
        found.append({"path": path, "message": message})
    return found


def error_document(error: WireError) -> dict[str, Any]:
    return {"error": {"code": error.code, "message": error.message, "errors": error.errors}}


def to_jsonable(value: Any) -> Any:
    """Replace every non-finite float by its text, recursively."""
    if isinstance(value, float):
        if math.isnan(value):
            return "NaN"
        if math.isinf(value):
            return "Infinity" if value > 0 else "-Infinity"
        return value
    if isinstance(value, Mapping):
        return {key: to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(item) for item in value]
    return value


def dumps(value: Any) -> str:
    return json.dumps(to_jsonable(value), ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def _no_constant(name: str) -> Any:
    raise ValueError(f'{name} is not valid JSON (write non-finite numbers as the text "{name}")')


def loads(text: str | bytes) -> Any:
    """JSON text to a value; ``NaN`` and ``Infinity`` as bare words are refused."""
    try:
        return json.loads(text, parse_constant=_no_constant)
    except ValueError as error:
        raise InvalidInput(f"the request is not valid JSON: {error}") from None


_SAFE = re.compile(r"[A-Za-z0-9_.-]+")


def safe_name(text: str) -> bool:
    return _SAFE.fullmatch(text) is not None


class WireBytes:
    """``bytes``: in Python only ``bytes``; in JSON standard base64 with padding (RFC 4648 §4,
    R-FUNC-SPEC-018), read and written by the JSON codec's rule."""

    def __get_pydantic_core_schema__(self, source: Any, handler: Any) -> Any:
        from pydantic_core import core_schema

        return core_schema.json_or_python_schema(
            json_schema=core_schema.no_info_plain_validator_function(self.from_json),
            python_schema=core_schema.no_info_plain_validator_function(self.validate),
            serialization=core_schema.plain_serializer_function_ser_schema(self.encode, when_used="json"),
        )

    @staticmethod
    def validate(value: Any) -> bytes:
        from pydantic_core import PydanticCustomError

        if not isinstance(value, bytes):
            raise PydanticCustomError("bytes_type", f"expected bytes, got {type(value).__name__}")
        return value

    @staticmethod
    def from_json(value: Any) -> bytes:
        import base64
        import binascii

        from pydantic_core import PydanticCustomError

        if not isinstance(value, str):
            raise PydanticCustomError("wire_bytes", "expected base64 text")
        try:
            raw = base64.b64decode(value.encode("ascii"), validate=True)
        except (binascii.Error, UnicodeEncodeError):
            raise PydanticCustomError("wire_bytes", "expected standard base64 with padding") from None
        if base64.b64encode(raw).decode("ascii") != value:
            raise PydanticCustomError("wire_bytes", "expected standard base64 with padding")
        return raw

    @staticmethod
    def encode(value: bytes) -> str:
        import base64

        return base64.b64encode(value).decode("ascii")


Base64Bytes = Annotated[bytes, WireBytes(), WithJsonSchema({"type": "string", "contentEncoding": "base64"})]
