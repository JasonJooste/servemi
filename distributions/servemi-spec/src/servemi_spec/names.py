"""Name rules shared by the spec and the package config (MVP-D-005, R-FUNC-SPEC-004, -011)."""

from __future__ import annotations

import base64
import binascii
import keyword
import re

SNAKE_NAME = re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)*$")
KEBAB_NAME = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
RECORD_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
EXAMPLE_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
MODULE_PATH = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")
ENTRY = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*):([A-Za-z_][A-Za-z0-9_]*)$")

#: Every name a generated package derives from its package name starts with this (MVP-D-059).
MODEL_PREFIX = "servemi-model-"
METADATA_NAME_MAX = 64
ENVIRONMENT_NAME_MAX = 16
DESCRIPTION_MAX = 1000


def distribution_name(name: str) -> str:
    """``knn-model`` -> ``servemi-model-knn-model``: the distribution, deb and command of a package."""
    return MODEL_PREFIX + name


def module_name(name: str) -> str:
    """``knn-model`` -> ``servemi_model_knn_model``: the import name of a package."""
    return distribution_name(name).replace("-", "_")


def check_snake_name(name: str) -> str:
    """Return ``name`` if it is a valid input/output/parameter/artifact name, else raise ValueError."""
    if not SNAKE_NAME.match(name):
        raise ValueError(
            f"name {name!r} must be lowercase letters, digits and single underscores, "
            "starting with a letter (expected ^[a-z][a-z0-9]*(_[a-z0-9]+)*$)"
        )
    if keyword.iskeyword(name):
        raise ValueError(f"name {name!r} is a Python keyword")
    return name


def check_kebab_name(name: str, max_length: int) -> str:
    if not KEBAB_NAME.match(name):
        raise ValueError(
            f"name {name!r} must be lowercase letters, digits and single hyphens, "
            "starting with a letter (expected ^[a-z][a-z0-9]*(-[a-z0-9]+)*$)"
        )
    if len(name) > max_length:
        raise ValueError(f"name {name!r} is {len(name)} characters (expected at most {max_length})")
    return name


def decode_base64(text: str) -> bytes:
    """Decode standard base64 with padding (RFC 4648 section 4); URL-safe or unpadded text fails."""
    if not isinstance(text, str):
        raise ValueError("base64 must be a string")
    if len(text) % 4 or not re.fullmatch(r"[A-Za-z0-9+/]*={0,2}", text):
        raise ValueError("not standard base64 with padding (RFC 4648 section 4)")
    try:
        return base64.b64decode(text, validate=True)
    except binascii.Error as error:
        raise ValueError(f"not standard base64 with padding: {error}") from None
