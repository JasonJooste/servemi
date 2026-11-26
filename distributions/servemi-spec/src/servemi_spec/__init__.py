"""ServeMI's spec as a library (R-REUSE-001): schema, validation, YAML and JSON, integrity, export.

This package depends on no other ServeMI distribution.
"""

from servemi_spec import pykind
from servemi_spec.errors import SpecError, field_path, format_errors
from servemi_spec.export import export_json_schema
from servemi_spec.integrity import check_integrity, code_hashes, make_integrity, sha256_file, spec_hash
from servemi_spec.models import (
    INDEX_TABLE,
    SPEC_VERSION,
    SUPPORTED_PYTHONS,
    Choice,
    Spec,
    check_target_python,
    classify_source,
    default_target_python,
    is_development_source,
    python_versions_admitted,
)
from servemi_spec.partial import PartialSpec
from servemi_spec.serialise import (
    SPEC_HEADER,
    dump_spec_json,
    dump_spec_yaml,
    load_spec_file,
    load_spec_json,
    load_spec_yaml,
    spec_data,
    validate_spec_data,
)
from servemi_spec.workspace import check_workspace, example_files

__version__ = "0.1.0"

__all__ = [
    "INDEX_TABLE",
    "SPEC_HEADER",
    "SPEC_VERSION",
    "SUPPORTED_PYTHONS",
    "PartialSpec",
    "Choice",
    "Spec",
    "SpecError",
    "check_integrity",
    "check_workspace",
    "check_target_python",
    "classify_source",
    "default_target_python",
    "code_hashes",
    "dump_spec_json",
    "dump_spec_yaml",
    "example_files",
    "export_json_schema",
    "field_path",
    "format_errors",
    "is_development_source",
    "load_spec_file",
    "load_spec_json",
    "load_spec_yaml",
    "make_integrity",
    "pykind",
    "python_versions_admitted",
    "sha256_file",
    "spec_data",
    "spec_hash",
    "validate_spec_data",
]
