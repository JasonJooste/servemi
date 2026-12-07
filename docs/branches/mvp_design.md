# Software Design Description
## For ServeMI — MVP phase

Version 1.1  
Prepared by Jason Jooste  
Personal open-source project  
2026-12-07

> **Status:** merged into `main` (2026-12-07) (features 1 to 42, `mvp-poc`, `mvp-spec`, `mvp-config`, `mvp-import`, `mvp-package`, `mvp-runtime`, `mvp-test`, `mvp-archive`, `mvp-mlflow`, `mvp-deb`, `mvp-rest`, `mvp-release`, `mvp-mlflow-config`, `mvp-scalar-tensor`, `mvp-shape-literals`, `mvp-init-signature`, `mvp-artifact-suggestion`, `mvp-example-suggestion`, `mvp-authors-suggestion`, `mvp-venv`, `mvp-suggested-alignment`, `mvp-io-descriptions`, `mvp-lean-dependencies`, `mvp-open-ranges`, `mvp-lowest-pythons`, `mvp-inference-runtime`, `mvp-example-paths`, `mvp-example-carry`, `mvp-local-runtime`, `mvp-package-clarity`, `mvp-codec`, `mvp-config-names`, `mvp-package-prefix`, `mvp-command-names`, `mvp-help-config`, `mvp-venv-detect`, `mvp-suggested-templates`, `mvp-accel-index`, `mvp-mlflow3`, `mvp-install-python`, `mvp-table-example-row` and `mvp-pypi`, are done). Every decision below is accepted; the feature plan and its progress are in [SRS §2.6](mvp_requirements.md#26-apportioning-of-requirements). Open questions are in the [MVP SRS appendix](mvp_requirements.md#appendix-a-open-questions).

## Table of Contents
<!-- TOC -->
* [1. Introduction](#1-introduction)
  * [1.1 Document Purpose](#11-document-purpose)
  * [1.2 Subject Scope](#12-subject-scope)
  * [1.3 Definitions, Acronyms, and Abbreviations](#13-definitions-acronyms-and-abbreviations)
  * [1.4 References](#14-references)
  * [1.5 Document Overview](#15-document-overview)
* [2. Design Overview](#2-design-overview)
  * [2.1 Stakeholder Concerns](#21-stakeholder-concerns)
  * [2.2 Selected Viewpoints](#22-selected-viewpoints)
* [3. Design Views](#3-design-views)
* [4. Decisions](#4-decisions)
* [5. Appendixes](#5-appendixes)
<!-- TOC -->

## Revision History

| Name | Date | Reason For Changes | Version |
|------|------|--------------------|---------|
| Jason Jooste | 2026-11-26 | First draft. | 0.1 |
| Jason Jooste | 2026-12-03 | The phase is complete: features 1 to 41 are merged and the success test is shown; ready to merge into `main`. | 1.0 |
| Jason Jooste | 2026-12-07 | Feature 42, the first release: MVP-D-070; MVP-V-017 and MVP-V-001 revised. | 1.1 |

## 1. Introduction

### 1.1 Document Purpose

This document fixes **how** the MVP of ServeMI is built: the exact field names, file layouts, module names, protocols and messages that the [vision SDD](../vision_design.md) leaves illustrative, and the decisions taken to fix them. It is written for whoever implements an MVP feature branch. It follows the vision's design principles (vision SDD §2.3) and decisions (D-nnn) without repeating them, and implements the [MVP SRS](mvp_requirements.md). What a feature branch settles while building goes back into this document in the same branch ([CONTRIBUTING.md](../../CONTRIBUTING.md#feature-branches)).

### 1.2 Subject Scope

The MVP as scoped in [MVP SRS §1.2](mvp_requirements.md#12-product-scope): the `servemi-spec` library, the `servemi` CLI with the pure-Python importer, the MLflow importer, the Python, Debian and REST packagers, the JSON codec, `servemi-archive`, and the runtime of the generated packages. Excluded: everything the vision tags P2 or later.

### 1.3 Definitions, Acronyms, and Abbreviations

This document uses the [vision SRS glossary](../vision_requirements.md#13-definitions-acronyms-and-abbreviations), the vision SDD's terms (inference runtime, template) and the [MVP SRS terms](mvp_requirements.md#13-definitions-acronyms-and-abbreviations), plus:

| Term | Definition |
|------|------------|
| `<pkg>` | A generated package's distribution name: `servemi-model-` and `package.name` from its package config (by default the spec name), so `knn-model` is the distribution `servemi-model-knn-model` (MVP-D-059). Its command, deb, install root and config directories carry the same name. |
| `<mod>` | Its Python import name: `<pkg>` with `-` replaced by `_` (`servemi_model_knn_model`). |
| `<rest>` | A REST package's distribution name: `servemi-model-` and `rest.name` (by default `<package.name>-rest`): its deb, install root `/opt/<rest>/`, config `/etc/<rest>/` and service `<rest>.service`. |
| `<Wrapper>` | The package wrapper's class name: `Model` in every package, with `Config` as its config class. *Revised in MVP-D-056: it used to come from `metadata.name` (`knn-model` → `KnnModel`).* |
| `<PREFIX>` | The package's env prefix, `package.env_prefix` (by default from `metadata.name`, `KNN_MODEL`). |
| Field path | A dotted path into a document, with list indexes: `io.inputs.image.shape[1].max`. |
| JCS | The JSON Canonicalization Scheme, RFC 8785. |
| Level | A precedence level (vision D-030). |

### 1.4 References

| Reference | Type | Location |
|-----------|------|----------|
| Vision SDD | Normative | [`../vision_design.md`](../vision_design.md) |
| MVP SRS | Normative | [`mvp_requirements.md`](mvp_requirements.md) |
| RFC 8785 (JCS) | Normative (MVP-D-006) | <https://www.rfc-editor.org/rfc/rfc8785> |
| PEP 751 (`pylock.toml`), PEP 503, PEP 668, PEP 639 | Normative | <https://peps.python.org/> |
| YAML 1.2.2 | Normative (MVP-D-003) | <https://yaml.org/spec/1.2.2/> |
| Debian Policy (maintainer scripts, binary package layout) | Informative | <https://www.debian.org/doc/debian-policy/> |

### 1.5 Document Overview

Section 2 lists the concerns and viewpoints. Section 3 holds the design views (`MVP-V-nnn`), each citing the vision views and requirement IDs it details. Section 4 holds the decisions (`MVP-D-nnn`): context, the options considered, the outcome and when to revisit it. Every ID this document defines starts with `MVP-`, so it can never clash with a vision ID (MVP-D-001). Names, paths and messages in this document are binding for the MVP. Where an example shows a value, the value is illustrative but its form is not.

## 2. Design Overview

### 2.1 Stakeholder Concerns

| Stakeholder | Concerns | Addressed by |
|-------------|----------|--------------|
| ServeMI developer (feature branches) | Knowing exactly what to build and where; testable units | MVP-V-001, MVP-V-004, MVP-V-017 |
| Model porter | Exact spec and config fields; clear import failures | MVP-V-002, MVP-V-005, MVP-V-006 |
| Model consumer | A predictable generated CLI, API, wire format and REST server | MVP-V-008, MVP-V-010, MVP-V-012, MVP-V-015 |
| Repository maintainer | Reproducible package runs; nothing published untested | MVP-V-007, MVP-V-011, MVP-V-016 |
| Reader of generated code | Plain, short generated files | MVP-V-008, MVP-V-009 |

### 2.2 Selected Viewpoints

| Viewpoint | Used? | Views |
|-----------|-------|-------|
| Composition | ✅ | MVP-V-001 (repository), MVP-V-008 (generated package), MVP-V-015 (REST package) |
| Logical | ✅ | MVP-V-004 (internal interfaces) |
| Information | ✅ | MVP-V-002 (spec), MVP-V-003 (package config), MVP-V-005 (workspace files), MVP-V-011, MVP-V-013, MVP-V-016 |
| Interaction | ✅ | MVP-V-005 (import), MVP-V-007 (packaging), MVP-V-011 (package test), MVP-V-013 (fetch) |
| Interface | ✅ | MVP-V-006 (config, flags, env), MVP-V-008 (generated API and CLI), MVP-V-010 (serve session), MVP-V-012 (wire format), MVP-V-015 (REST), MVP-V-016 (archive commands) |
| Patterns | ✅ | MVP-V-009 (code generation) |
| Deployment | ✅ | MVP-V-014 (Debian package), MVP-V-017 (CI and release) |
| State dynamics, Concurrency | ✅ | MVP-V-010 (as vision V-007, with the frame format) |
| Algorithm | ✅ | Inside MVP-V-005 (annotation mapping), MVP-V-006 (merge), MVP-V-007 (lock reuse) |
| Physical, Resources | ❌ N/A | No owned infrastructure; no resource budgets beyond R-PERF-001. |

## 3. Design Views

### MVP-V-001 Repository layout and test suites
- **Viewpoint:** Composition
- **Details:** vision V-002
- **Implements:** R-INST-001, R-REUSE-001, R-MAINT-001, R-POC-001, R-POC-002, R-COMP-001
- **Representation:** one uv workspace (MVP-D-002).

```
servemi/
├── pyproject.toml                    # uv workspace root; dev tools (pytest, ruff==<pinned>, sybil, mkdocs)
├── distributions/
│   ├── servemi-spec/                 # servemi_spec: models, validation, YAML/JSON, integrity, JSON Schema export
│   │   └── src/servemi_spec/yamlconf.py        # strict YAML, merge rule, scope table (also used by the runtime)
│   ├── servemi-inference-runtime/    # servemi_inference_runtime: what a generated Python package imports (MVP-D-050)
│   ├── servemi/                      # the distribution servemi-cli (MVP-D-070): CLI, import machinery, pure-Python importer (griffe) and its steps-module templates/, package machinery
│   ├── servemi-import-mlflow/        # servemi_import_mlflow: signature, sources, and the steps module `_runtime/steps.py` (MIT-0)
│   ├── servemi-package-python/       # servemi_package_python: templates/ (MIT-0)
│   ├── servemi-package-deb/          # servemi_package_deb: tree, testing, templates/ (maintainer scripts, copyright, install.env; MIT-0)
│   ├── servemi-package-rest/         # servemi_package_rest: templates/, _runtime/app.py, _runtime/session.py
│   └── servemi-archive/              # servemi_archive: layout, publish, serve
│   (each: pyproject.toml, src/<module>/, tests/)
├── tests/
│   ├── reference/                    # reference models (MVP-D-023) and their configs
│   └── e2e/                          # end-to-end suites (SRS §4)
├── poc/serve-session/, poc/codegen/  # R-POC-001, R-POC-002, each with run.sh
├── docs/guide/                       # user documentation, MkDocs + Sybil (MVP-D-024)
├── scripts/                          # check_spdx.py (R-COMP-001), check_versions.py, gen_docs.py, ci_checks.py (CI, MVP-V-017)
├── mkdocs.yml, CHANGELOG.md, LICENSE
└── .github/workflows/                # MVP-V-017
```

Dependencies between distributions are exact pins of the shared version (`servemi-spec==0.1.0`): `servemi-cli` → `servemi-spec`; `servemi-import-mlflow` → `servemi-cli`, `servemi-spec`; `servemi-inference-runtime` → `servemi-spec`; `servemi-package-python` → `servemi-cli`, `servemi-spec`; `servemi-package-deb` → `servemi-cli`, `servemi-spec`, `servemi-package-python`; `servemi-package-rest` → `servemi-cli`, `servemi-spec`, `servemi-package-python`, `servemi-package-deb`, `servemi-inference-runtime`; `servemi-archive` → `servemi-cli`, `servemi-spec` (it reuses the run checks of `servemi package test`, MVP-D-034). `servemi` finds importers and packagers in a fixed table of names → `(distribution, module)` and, when one isn't installed, fails with "no packager 'deb' installed; install servemi-package-deb (`uv tool install servemi-cli --with servemi-package-deb`, or `pip install servemi-package-deb`)" (vision D-006), and likewise for importers.

- **Inside `servemi`:** `servemi.cli` (the command table and `main`), `servemi.commands.<command>` (one module per command: its options model and `run`), `servemi.levels` (`documents`, the checks per level; `builders`, the spec builder; `source`, the one pydantic-settings source; `flags`, field-flag parsing; `paths`, field-path lookups; `startup`, config, variables and logging), `servemi.config`, `servemi.package_config`, `servemi.importer_config`, `servemi.errors`, `servemi.interfaces` (MVP-V-004), `servemi.importers` (the importer table; `importers.python` is the pure-Python importer: `extract` reads the code, `typemap` maps annotations, `steps` writes the steps module, `code` copies the code, `venv` reads a virtual environment's files) and `servemi.importing` (the import run: `pipeline`, `workspace`, `defaults`, `files`, `example_facts`, `suggested`). Every error line on stderr is `servemi <command>: <message>` (`<tool>: <message>` from a command named after a distribution, MVP-D-060), except an unknown command's, which is `servemi: unknown command '<x>'` followed by the command list; log lines are `LEVEL: message`, or with `log.format: json` one object `{"level", "logger", "message"}` per line. `servemi --version` prints `servemi <version>`. `servemi` with no arguments prints the command list and exits 2, as does an unknown command, while `servemi --help` exits 0; `-i` is checked before anything else is read (R-INT-002); an unexpected exception is one `internal error` line and exit 1.
- **More information:** test suites per feature are in SRS §4. Unit tests live beside each distribution; `tests/e2e/` needs Docker (deb, REST) and is marked `e2e`.

### MVP-V-002 Spec schema
- **Viewpoint:** Information
- **Details:** vision V-003, D-011, D-012, D-015, D-016, D-017, D-024
- **Implements:** R-FUNC-SPEC-001–012, R-FUNC-SPEC-014–016, R-FUNC-SPEC-019, R-FUNC-SPEC-020, R-FUNC-SPEC-023, R-INT-010, R-INT-011
- **Representation:** a complete MVP spec, as `servemi import` writes it. Every field shown is the full set. Import always writes every field, optional ones included (as `null` or empty), so a complete spec has no implicit defaults; Keys that apply only to some variants (`path` on bundled artifacts, `minimum`/`maximum`/`enum` on some column types, `name`/`min`/`max` on resizable dimensions) are absent elsewhere. `Spec` requires every other key except the field descriptions of R-FUNC-SPEC-020 (on inputs, outputs, parameters, inference args, record fields and columns), which the models accept absent: import writes them as `null` on inputs and outputs (MVP-D-048) and leaves the rest absent; `metadata.description` is required.

```yaml
# generated by servemi import; edit the suggested config instead
servemi_spec: "0"                       # ServeMI's major version: 0 during 0.x
metadata:
  name: knn-model                       # ^[a-z][a-z0-9]*(-[a-z0-9]+)*$, ≤ 64
  version: 1.0.0                        # PEP 440
  description: k-nearest-neighbour classifier for 4-feature vectors.
  authors:                              # ≥ 1
    - name: Ada Example
      email: ada@example.org            # optional
  license: MIT                          # SPDX expression
  source: https://github.com/example/knn
  citation: null                        # optional, plain text (e.g. BibTeX)
  tags: []                              # optional
environment:
  name: null                            # optional; ^[a-z][a-z0-9]*(-[a-z0-9]+)*$, ≤ 16
  python: ">=3.11"                      # PEP 440 specifier; may admit nothing below 3.11 (MVP-D-007)
  dependencies:                         # PEP 508; no URLs, no local versions, no markers
    - numpy>=1.26,<3
  index: null                           # optional https:// URL of an accelerator index
  devices: [cpu]                        # MVP: exactly [cpu]
  system:
    apt: []                             # must be empty in the MVP (P3)
    conda: []                           # must be empty in the MVP (P5)
artifacts:                              # name → file | group; names as MVP-D-005
  weights:
    source: https://example.org/knn/v1/weights.npy
    sha256: 9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08
    size: 6400
  labels:
    source: bundled
    path: labels.json                   # relative to the workspace's bundled/
    sha256: …
    size: 210
  # a group (MLflow): {files: {<relative path>: {source, sha256, size}}}
model:
  code:
    dir: code
    entry: knn.model:KnnModel           # pure Python only; null for other sources
    steps: _servemi_steps               # always (MVP-D-009)
  inference_args:                       # name → python-kind schema (MVP-D-004)
    device:
      type: string                      # reserved: filled from runtime config
    leaf_size:
      type: integer
      minimum: 1
      default: 30
      description: Leaf size of the search tree.
$defs:                                  # named record types (MVP-D-004)
  Neighbour:
    type: object
    properties:
      label:
        type: string
      distance:
        type: number
        minimum: 0
    required: [label, distance]
    additionalProperties: false
io:
  batched: false
  casting: safe                         # safe (default) or exact: what the IO classes cast (MVP-D-057)
  inputs:                               # name → field; names as MVP-D-005
    features:
      kind: tensor
      dtype: float32
      shape: [4]                        # after the batch dimension; int or {name, min, max}
      description: Feature vector.
  parameters:                           # name → python-kind schema
    top_k:
      type: integer
      minimum: 1
      default: 3
  outputs:
    neighbours:
      kind: python
      schema:
        type: array
        items:
          $ref: "#/$defs/Neighbour"
examples:                               # ≥ 1, single items only
  - name: first                         # ^[a-z0-9][a-z0-9_-]*$, unique
    request:
      inputs:
        features:
          file: examples/first-features.npy
          sha256: …
      parameters:
        top_k: 1
    response:                           # optional
      outputs:
        neighbours:
          - label: setosa
            distance: 0.0
    tolerance:
      atol: 0.0
      rtol: 0.0
integrity:
  spec: 5e8f…                           # MVP-D-006
  code:
    _servemi_steps.py: …
    knn/__init__.py: …
    knn/model.py: …
```

Field kinds, in full:

| Kind | Keys | Notes |
|------|------|-------|
| `tensor` | `kind`, `dtype`, `shape`, `description` | `dtype` ∈ `bool uint8 int8 int16 int32 int64 float16 float32 float64`. `shape` lists the dimensions after the batch dimension: an integer ≥ 1, or `{name, min, max}` with `1 ≤ min ≤ max`; dimension names are unique within the field. A scalar tensor has `shape: []`. |
| `table` | `kind`, `columns`, `description` | `columns`: name → `{type, nullable, minimum, maximum, enum, description}`. `type` ∈ `bool int float str datetime date`; `nullable` defaults to `false` (written explicitly); `minimum`/`maximum` only for `int` and `float`; `enum` only for `str`. Column names are any non-empty string (MVP-D-005). |
| `python` | `kind`, `schema`, `description` | `schema` is a python-kind schema (MVP-D-004). |

`io.casting` (`safe`, the default import writes, or `exact`) is the one rule for what a package does with a value that isn't exactly what the IO says, for inputs and outputs alike (MVP-D-057). `safe`: a tensor given as a list, a tuple, a number or an array of another dtype becomes an array of the declared dtype when numpy calls the cast safe and the value isn't a bool, which never becomes a number (`np.can_cast(…, "safe")`: `int16` to `float32` is, `float64` to `float32` isn't, so a plain list of Python floats, which numpy makes `float64`, is refused for a `float32` field: give an array of that dtype, or declare `float64`); a table column follows the same rule (an integer for a `float` column, never a bool for a number). `exact`: a tensor must be a numpy array (or numpy scalar, for no dimensions) of the declared dtype, and a table's columns must have the declared pandas dtypes. A table cell is checked by its column's type: under `safe` a `float` column also takes integers, and nothing else is cast (a `bool` is not an `int`, as in the spec's JSON Schema; the same holds for tensors). Python-kind values are never converted under either rule: the IO classes are pydantic-strict, so `"1"` is not an `int` (an `int` for a `float` is still accepted, as in JSON).

Validation rules beyond the table: an input and a parameter may share a name, but two inputs or two outputs may not; `artifact_paths` names (MVP-V-005) equal the artifact names; a bundled artifact or example file is at most 10 MiB and all bundled files together at most 50 MiB; `environment.index` is required to be `null` unless a dependency is in the index table (MVP-V-005); sources are `https://` URLs, `bundled`, or development sources (a local path, `file://`, or `http://` to a loopback host, MVP-D-008). Inline example values use the JSON wire form of their kind (MVP-V-012). The details settled while building the spec library are in MVP-D-028.

- **More information:** `servemi_spec.Spec` is the pydantic model of this document, with `extra="forbid"` everywhere; `servemi_spec.PartialSpec` mirrors it with every field optional; it is used only to check, per level, that every path exists (unknown paths fail naming the file or variable). Values are validated once, on the merged data (R-FUNC-IMP-011). The spec name is `<metadata.name>-<environment.name>`, or `<metadata.name>` alone. Spec files are UTF-8, written by `servemi_spec.dump_spec_yaml` in the field order above, block style, with lists of scalars in flow style on one line.

### MVP-V-003 Package config schemas
- **Viewpoint:** Information
- **Details:** vision V-003, D-002, D-033, D-034, D-035, D-049
- **Implements:** R-FUNC-CFG-003–006, R-FUNC-PKG-004, R-FUNC-PKG-007, R-FUNC-PKG-009
- **Representation:** the three MVP package configs. Each one extends the one above it (`RestConfig(DebConfig(PythonConfig))`); `# default` marks the values the config stage fills in when nothing sets them.

```yaml
# python
packager: python
package:
  name: knn-model                       # default: the spec name; the distribution is servemi-model-<name> (MVP-D-059)
  version: 1.0.0                        # default: metadata.version
  env_prefix: KNN_MODEL                 # default: from metadata.name; ^[A-Z][A-Z0-9]*(_[A-Z0-9]+)*$
target:                                 # the target environment (vision D-035)
  python: "3.12"                        # Choice from the spec's environment.python; default: the newest supported CPython it admits
archive: file:///home/ada/.local/share/servemi/archive/   # default: the local archive (R-FUNC-CFG-002)
integrity:
  package_config: …                     # MVP-D-006
```

```yaml
# deb: adds
deb:
  release: noble                        # MVP: only noble (default)
  arch: amd64                           # MVP: only amd64 (default)
  install_root: /opt/servemi-model-knn-model # default: /opt/<pkg>; the model deb's only (the REST deb uses /opt/<rest>/)
  maintainer: Ada Example <ada@example.org>   # required: Debian's Maintainer field
  package_source:                       # required, exactly one key
    index: https://example.org/simple/  # a PEP 503 index (file:// allowed)
    # wheels: file:///srv/wheels/       # or a directory of wheels
```

```yaml
# rest: adds
rest:
  name: knn-model-rest                  # default: <package.name>-rest (the REST deb is servemi-model-<name>)
  env_prefix: KNN_MODEL_REST            # default: <package.env_prefix>_REST; the REST server's <REST_PREFIX>
```

The three classes are `servemi.package_config.PythonConfig`, `DebConfig` and `RestConfig` (MVP-D-029). `target.python` is a `servemi_spec.Choice` field: its validator receives the spec, passed in pydantic's validation context (`model_validate(data, context={"spec": spec})`; without it validation fails), and rejects a version outside the spec's `environment.python`, naming the range. The section is called `target`, not `environment`, so that no package-config path equals a spec path. No package-config path equals a spec path, apart from the top-level `integrity` block each document has for itself (tested over the three models). Host and port of the REST server are runtime config of the REST package, not package config (CON-9 test: two deployments of one package differ).

### MVP-V-004 Internal interfaces
- **Viewpoint:** Logical
- **Details:** vision V-004, D-006, D-028, D-045, D-047
- **Implements:** R-FUNC-IMP-001, R-FUNC-IMP-003, R-FUNC-PKG-001, R-FUNC-PKG-004, R-FUNC-PKG-016, R-FUNC-INF-006
- **Representation:** the protocols in `servemi.interfaces`; the JSON codec is `servemi_inference_runtime.codec_json`. Internal, no stability promise.

```python
class Importer(Protocol):
    name: ClassVar[str]                              # "python", "mlflow"
    distribution: ClassVar[str]                      # "servemi-cli", "servemi-import-mlflow"
    config_model: ClassVar[type[BaseModel]]         # importer config (MVP-D-012)
    def download(self, ref: str, config: BaseModel, cache: ArtifactCache) -> Source: ...
        # resolve ref and revision; download remote files into the cache; never runs model code
    def extract(self, source: Source, config: BaseModel, given: dict) -> Extraction: ...
        # given = the examples the other levels give; Extraction(extracted, defaults, importer,
        #   suggestions: dict[FieldPath, Value], notes: dict[FieldPath, str], errors, meta,
        #   license_evidence, state)
    def check(self, spec_data: dict, extraction: Extraction) -> list[str]: ...
        # what the merged data must satisfy that only the source knows (artifact_paths names)
    def canonicalise(self, source: Source, config: BaseModel, spec: Spec, code: Path,
                     extraction: Extraction) -> None: ...
        # after a successful merge: copy user code into code/ and write code/_servemi_steps.py

class Packager(Protocol):
    name: ClassVar[str]                              # "python", "deb", "rest"
    config_model: ClassVar[type[PackageConfig]]
    def config_defaults(self, spec: Spec) -> dict[FieldPath, Value]: ...
    def lock_requests(self, spec: Spec, config: PackageConfig) -> list[LockRequest]: ...
        # python, deb: the model's environment; rest adds the REST environment
    def generate(self, spec: Spec, workspace: Path, config: PackageConfig,
                 locks: dict[str, Path], sidecars: Sidecars, out: Path) -> None: ...
    def assemble(self, src: Path, dist: Path) -> list[Path]: ...
    def test(self, distributable: Path, run: Path, *, artifact_cache: Path | None = None) -> TestOutcome: ...   # MVP-V-011

class Codec(Protocol):                               # servemi_inference_runtime.codec_json is the only one
    media_type: ClassVar[str]                        # "application/json"
    def decode(self, data: bytes, model: type[BaseModel]) -> BaseModel: ...
    def encode(self, value: BaseModel) -> bytes: ...
```

`Source` holds the model's directory (`root`), the reference as given, the resolved revision, the directories to skip when copying code (the spec and package workspaces) and the non-code files the spec declares. `Extraction.notes` give the reason a field is a gap, `errors` are problems no level can fill (an annotation the spec can't express), and `state` is what `canonicalise` needs from `extract`. An importer is found through `servemi.importers.IMPORTERS`, a fixed table of names to `(distribution, module)`; the module's `IMPORTER` is its class. `Spec` and `PartialSpec` are separate types, so `generate` can't receive an incomplete spec. The JSON codec is `model.model_validate_json` and `json.dumps(model_dump(mode="json", by_alias=True))` with non-finite floats written as text and `allow_nan=False`, because the generated models' field types hand their JSON values to `codec_json`, which holds every JSON form (MVP-D-015, MVP-D-032, MVP-V-012; *revised in MVP-D-057: the models used to carry the wire form themselves*).

### MVP-V-005 Import run
- **Viewpoint:** Interaction + Information + Algorithm
- **Details:** vision V-005, D-020, D-022–D-029
- **Implements:** R-INT-001, R-INT-002, R-FUNC-IMP-001–007, R-FUNC-IMP-009–014, R-FUNC-IMP-019, R-FUNC-IMP-020, R-SEC-002
- **Representation:** the stages of `servemi import <source> <ref>`, in order.

```
1 config   ServeMI config (at start-up) and the importer's config (MVP-D-012); reject unknown SERVEMI__ vars
2 download   importer.download → Source (files in ~/.cache/servemi/artifacts/sha256/<hash>, MVP-D-014)
3 extract    importer.extract(source, config, given) → extracted, defaults, suggestions, notes, meta;
             `given` is the examples the levels other than the extracted one give (MVP-D-030)
4 levels     field defaults · user defaults · extracted · env · --config files · flags   (MVP-V-006)
5 merge      merge_levels → data + origin per leaf; late defaults; bundled and example files read,
             checksummed and size-checked (MVP-D-030); no spec name → exit 2, write nothing
6 workspace  specs/<spec name>/<UTC timestamp>/ ; specs/.gitignore
7 validate   Spec.model_validate(data) without `integrity` (written in 9), the extraction's notes that no
             level filled, importer.check; any problem → suggested config with empty gaps, sidecar,
             the example files it names by their workspace path (MVP-D-052), latest → this run,
             prune, exit 2
8 canonicalise (success only) importer.canonicalise → code/; copy bundled/ and examples/
9 integrity  integrity.spec and integrity.code (MVP-D-006); write spec.yaml
10 finish    sidecar, suggested config, latest → this run, prune failed runs, report
```

**Defaults** (R-FUNC-IMP-005). Each is logged as `default: <path> = <value> (<reason>)`:

| Field path | Default | Applies to |
|------------|---------|-----------|
| `metadata.tags` | `[]` | all |
| `metadata.citation` | `null` | all |
| `environment.name` | `null` | all |
| `environment.devices` | `[cpu]` | all (the only MVP value) |
| `servemi_spec` | `"0"`, the spec version of this ServeMI | all |
| `environment.system.apt`, `environment.system.conda` | `[]` | all |
| `environment.index` | from the index table: `https://download.pytorch.org/whl/cpu` if a dependency is `torch`, `torchvision` or `torchaudio`; otherwise `null` | all |
| `io.batched` | `false` | pure Python (for MLflow it is extracted: pyfunc always takes batches) |
| `io.casting` | `safe` | all (MVP-D-057) |
| `io.outputs.predictions` | the name of a bare output | pure Python single annotated value; MLflow bare output |
| `io.inputs.data` | the name of an unnamed MLflow input (TensorSpec or ColSpec) | MLflow |
| `io.inputs.<name>.description`, `io.outputs.<name>.description` | `null`; the report adds a warning, `<path>: no description (set <path>.description)` (MVP-D-048) | all |
| `metadata.authors[i].email` | `null` | all |
| `examples[i].name` | `example-<i+1>` | all |
| `examples[i].tolerance` | `{atol: 0.0, rtol: 0.0}` | all |
| `examples[i].response`, `examples[i].request.parameters` | `null`, `{}` | all |
| `$defs` | `{}` | pure Python with `extract_io: false` (otherwise extracted: the records the annotations use); MLflow |
| `io.parameters`, `model.inference_args` | `{}` | pure Python with `extract_io: false` whose code has no `parameters` (`inference_args`) argument; if it has one, a gap. MLflow: `model.inference_args` is always `{}`, and `io.parameters` is extracted from `params` |
| an input, output or parameter name | the MLflow name made a ServeMI name (`input-ids` → `input_ids`) | MLflow names that break MVP-D-005, logged like any default |
| table `nullable` | `false` | all |

Fields with **no default** (gaps until a level sets them): `metadata.name`, `version`, `description`, `authors`, `license` (unless extracted, vision D-051), `source`; `environment.python`; `environment.dependencies` for pure Python; tensor bounds of resizable dimensions; a real example. Suggestions written for them (only when the field is still missing, so only in a failed import's suggested config): `environment.python: ">=3.11"`, or the MLflow model's `python_env.yaml` version's minor upwards, floored at 3.11, or, for a pure-Python model with `importer.venv` (or a `.venv` or `venv` in its directory, MVP-D-064), the venv's minor version, with `environment.dependencies` from its installed packages (MVP-D-046); tensor bounds `{name: dim<i>, min: <example size>, max: <example size>}` for each dimension the code leaves open; python-kind types read from example values.

**Gaps.** A field is a gap when validation says it is missing, or when the importer's `notes` give a reason for a path that no level filled (an annotation it can't read, an entry class it can't choose, an artifact the code names). Import lists every gap in one error (`<n> fields missing: <paths>`), then one line per reason, then the problems that are not gaps, and ends with the suggested config's path. A problem that is not a gap fails the same way: a validation error, an annotation the spec can't express, a signature and an example that disagree, a file that is missing, over the cap or whose stated checksum differs from its content.

**Pure-Python extraction** reads the user code directory statically, with griffe and ServeMI's annotation whitelist (MVP-D-010), never importing it. It finds the class named by `importer.entry` (`--importer.entry module:Class` on the command line, MVP-D-029; if the directory has exactly one class with a `predict` method, that class is the default; `tests` directories and `test_*` and `conftest` modules are not searched), its `__init__(self, artifact_paths: A, inference_args: I)` and `predict`, and maps them per R-FUNC-IMP-019: named arguments or one `inputs: <pydantic class>`; an optional `parameters: <pydantic class>`; a return of a pydantic class, one annotated value, or `dict` (names, kinds, tensor dtypes and ranks are facts read from the first example with a response; python-kind value types are suggestions, vision D-020). Unreadable annotations are gaps and unrepresentable ones fail; `extract_io: false` skips annotations entirely and `return_form` then gives the return shape (MVP-D-010). The importer's config fields are `entry`, `extract_io`, `return_form` and `venv`.

**MLflow extraction** reads `MLmodel`, `requirements.txt` and `python_env.yaml` (YAML and text, never `import mlflow` on the model), per R-FUNC-IMP-020 and MVP-D-011. Dependencies are `requirements.txt` with local versions stripped; every local version suffix, `+cpu` or `+cu…`, is stripped, and the index default comes from the index table as for any dependency (the MVP is `cpu` only). `pandas>=2.2.2` is added when the list lacks it. `metadata.version` is extracted from a `models:/<name>/<version>` reference, and `io.batched: true` always (pyfunc takes batches).

**The provenance sidecar** `spec-provenance.yaml`:

```yaml
meta:
  servemi_version: 0.1.0
  importer: {name: mlflow, distribution: servemi-import-mlflow, version: 0.1.0}
  importer_config: {output_form: unknown}
  model_ref: runs:/4f1c…/model
  resolved_revision: mlflow-run:4f1c…        # git:<sha>[-dirty] for a pure-Python dir in git; else null
  python: 3.12.7
  platform: linux-x86_64
  libraries: {mlflow: 2.20.3, pyyaml: 6.0.2}  # versions extraction read
  license_evidence: null                      # or {source, file, revision, text, license_files: [...]}
  spec_hash: 5e8f…                            # integrity.spec; null for a failed run
  generated_at: 2026-11-26T10:02:11Z          # kept from the previous successful run when its integrity block (spec and code) is the same
```

**The suggested config** `suggested-config.yaml`, plain block YAML, every leaf on one line (lists in flow style), so that every value is uncommented one line at a time. A commented line always has its `#` in column 0, followed by a space and then the line's own indentation, so deleting the `# ` puts the line exactly where it belongs (MVP-D-047):

```yaml
# Suggested config written by `servemi import python` at 2026-11-26T10:02:11Z.
# Pass it back with --config to re-import, or copy it out as your own file.
# Commented lines are values from other levels, with their origin; uncomment one to pin it.
# 1 suggestion: lines marked "# suggested".
# config: ../shared/knn.yaml
importer:
  entry: knn.model:KnnModel
metadata:
  name: knn-model
#   version: 1.0.0                     # env
#   description: k-nearest-…           # user default
  license:                             # missing
environment:
  python:                              # missing
#   python: ">=3.11"                   # suggested
#   devices: [cpu]                     # default
# io:
#   inputs:
#     features:
#       dtype: float32                 # extracted
```

A referenced `--config` file is only named by its `# config:` line; its values aren't repeated. Live values are flags and the live values of a suggested config passed back in. Missing fields are live keys with an empty value; a suggestion for one sits beside it as a `# suggested` line, so using it means replacing the empty line, and leaving both is a duplicate-key error, which is loud. A mapping whose leaves are all commented is commented too.

**Commands** (R-INT-001): `servemi import <importer> <ref>`, `servemi spec validate <spec.yaml>` (exit 0 valid, 2 invalid) and `servemi import-and-package <importer> <packager> <ref>` (MVP-V-007 has `servemi package <packager> <spec>`, MVP-V-011 `servemi package test`). Every command runs with stdin closed and never prompts; `-i` fails as R-INT-002 says, before anything is written. `import-and-package` takes the field flags of the spec, the importer's config and the package config.

**Workspace names:** UTC `YYYYMMDDTHHMMSSZ`, then `-2`, `-3`… on a collision. A workspace is *successful* when it holds `spec.yaml`. `latest` is a relative symlink written by an atomic rename.

### MVP-V-006 Configuration
- **Viewpoint:** Interface + Algorithm
- **Details:** vision D-030, D-031, D-032
- **Implements:** R-FUNC-CFG-001–003, R-FUNC-CFG-005, R-FUNC-CFG-008, R-FUNC-IMP-010–012, R-INT-004, R-INT-005, R-OBS-001
- **Representation:**

**ServeMI config** (`servemi.config.ServemiConfig`; with the importers' config in `servemi.importer_config` (MVP-D-029), they are ServeMI's two config modules, and one generated page documents both, R-FUNC-CFG-001):

| Field | Default | Env var |
|-------|---------|---------|
| `log.level` | `info` | `SERVEMI__LOG__LEVEL` |
| `log.format` | `text` (`text`, `json`) | `SERVEMI__LOG__FORMAT` |
| `specs_dir` | `./specs` | `SERVEMI__SPECS_DIR` |
| `packages_dir` | `./packages` | `SERVEMI__PACKAGES_DIR` |
| `archive_dir` | `$XDG_DATA_HOME/servemi/archive` | `SERVEMI__ARCHIVE_DIR` |
| `cache_dir` | `$XDG_CACHE_HOME/servemi` | `SERVEMI__CACHE_DIR` |
| `import.keep_failed_workspaces` | `5` | `SERVEMI__IMPORT__KEEP_FAILED_WORKSPACES` |
| `packaging.keep_failed_runs` | `5` | `SERVEMI__PACKAGING__KEEP_FAILED_RUNS` |
| `env.reject_unknown` | `true` | `SERVEMI__ENV__REJECT_UNKNOWN` |

`SERVEMI__SPEC__…`, `SERVEMI__PACKAGE__…` and `SERVEMI__IMPORTER__…` (the running importer's config, as in the `importer:` section) are document levels, not config, so no setting is named `spec`, `package` or `importer`.

**Generated package config** (`Config`, MVP-V-008; *revised in MVP-D-056, formerly `<Wrapper>Config`*): `device` (`cpu`), `codec` (`json`), `artifacts_dir` (`$XDG_CACHE_HOME/<pkg>/<version>`), `artifact_sources` (`[]`: URL prefixes, each tried as `<prefix>/sha256/<hash>`), `log.level`, `log.format`, `inference_args.<name>` (the spec's inference args except `device`), `env.reject_unknown`. Env vars `<PREFIX>__…`; files `/etc/<pkg>/config.yaml`, then `$XDG_CONFIG_HOME/<pkg>/config.yaml`.

**Levels and merge** (`yamlconf.py`, MVP-D-003, MVP-D-025; the same file in ServeMI and every package, the only config source of every pydantic-settings class). Each level is turned into a list of assignments `(path, value, origin)`:

- a YAML file: each leaf of each mapping; a `!replace` mapping is one assignment of the whole subtree; lists are leaves;
- env: `<PREFIX>__A__B__0__C=v` → path `a.b[0].c`, value parsed as a YAML 1.2 flow scalar or collection, except that a value for a string field is taken as raw text (so `SERVEMI__SPEC__METADATA__VERSION=1.10` is `"1.10"`, not `1.1`);
- flags: `--a.b[0].c v` or `--a.b[0].c=v` → path `a.b[0].c` (kebab-case segments → snake_case), value parsed the same way. *Revised in MVP-D-055: a generated package's flags are its own `argparse` options and take no index (`--artifact-sources "[a, b]"` sets the list); indexed flags are ServeMI's.*

Within one level, two assignments whose paths are equal or one is a prefix of the other fail, naming both. Across levels, assignments apply lowest first; an index assigns into an existing element and fails beyond its end; assigning a mapping path below a non-mapping value fails. The result is the merged data plus the origin of every leaf, which the suggested config uses. Validation then runs once on the merged data. Errors are printed as `<field path>: <message> (expected <type or value>)`, one per line, all at once.

**Flags** for document fields are collected by ServeMI's own parser before the command's options (MVP-D-013); they are not in `--help`. ServeMI's own config fields have field flags too (`--log.level debug`, `--specs-dir ./s`), parsed the same way but listed at the end of the `--help` of each command that reads them, apart from `env.reject_unknown` (MVP-D-029, MVP-D-063). A snake_case segment fails with "use --io.parameters.top-k.default". The flag reference is the hand-written page `docs/guide/reference/flags.md`.

**Unknown env vars:** at start-up every command, and a generated package's CLI and `from_env` (never the plain constructor, which reads no env vars), lists the environment's names under its prefix and fails (exit 2, or 4 in packages) on any that matches no field, naming it: "unknown environment variable SERVEMI__SPECS__DIR (no field `specs.dir`)". The rename table is empty throughout 0.x.

### MVP-V-007 Packaging run
- **Viewpoint:** Interaction + Algorithm
- **Details:** vision V-005, D-026, D-034, D-035, D-037, D-045
- **Implements:** R-INT-001, R-FUNC-PKG-001, R-FUNC-PKG-003, R-FUNC-PKG-015, R-FUNC-PKG-018, R-FUNC-PKG-020, R-FUNC-CFG-004, R-FUNC-CFG-006
- **Representation:** the stages of `servemi package <packager> <spec> [--package-config F]… [--lock F]`:

```
1 check     spec.yaml: Spec validation, integrity block, bundled and example checksums (MVP-D-006)
2 run       packages/<spec name>/<packager>/<UTC timestamp>/ ; packages/.gitignore
3 config    levels → package-config.yaml (+ integrity), suggested-package-config.yaml,
            package-config-provenance.yaml (meta + spec: {name, hash})
4 lock      per LockRequest: reuse, --lock, or resolve → pylock.toml (rest also pylock.rest.toml)
5 generate  packager.generate → src/   (python; deb adds src/deb/; rest adds src/rest/)
6 assemble  packager.assemble → dist/
```

A failed stage stops the run, leaves what it wrote, and exits 2 (bad inputs), 4 (the environment: `uv` missing or failing, MVP-D-031) or 1. A run is *successful* when `dist/` is complete.

**Lock** (MVP-D-019). The inputs hash is the sha256 of the JCS of `{dependencies, python, index, platform}`, where `dependencies` are the spec's requirements as written plus `servemi-inference-runtime>=0.1.0` (MVP-V-008, MVP-D-050), or for a REST lock the REST environment's (MVP-V-015), `python` the target version (resolved for the lowest patch release of it that the spec's range admits, MVP-D-029), `index` the accelerator index or `null`, and `platform` `x86_64-manylinux_2_28`. Resolution runs `uv pip compile` with `--python-version <python> --python-platform x86_64-manylinux_2_28 --generate-hashes` on a temporary `pyproject.toml` that lists the dependencies and, when `index` is set, declares it as an explicit uv index (`[[tool.uv.index]]` named `accelerator`, `explicit = true`) to which `[tool.uv.sources]` pins only the dependencies named in the accelerator index table (torch, torchvision, torchaudio), so every other package comes from PyPI (MVP-D-066); it writes `pylock.toml`; ServeMI then appends a `[tool.servemi]` table with `inputs_hash = "<hash>"` and `inputs = {dependencies = […], python = "…", index = "…", platform = "…"}`. Reuse: the newest `pylock*.toml` under `packages/<spec name>/*/*/` whose `tool.servemi.inputs_hash` equals the hash is copied in, and no resolver runs. `--lock F` is used when its hash matches; otherwise the run fails with "stale lock: <input> changed (was …, now …)". While ServeMI's own distributions are built from a checkout, the inputs also hold `local_wheels`, the hash of their source trees, and the table records it (MVP-D-053).

**Determinism.** Generation iterates mappings in spec order and file lists sorted, writes `\n` line endings and UTF-8, includes no timestamps, and copies the two sidecars verbatim. `servemi.package.source_hash(src)` is the sha256 over the sorted `<path>\0<sha256>\n` lines of every file under `src/`, leaving out `*-provenance.yaml` and `_servemi/build.json` (which records the ServeMI version, vision D-037).

### MVP-V-008 Generated Python package
- **Viewpoint:** Composition + Interface
- **Details:** vision V-006, D-018, D-048; MVP-D-054, MVP-D-055, MVP-D-056
- **Implements:** R-INT-020–022, R-INT-026, R-INST-002, R-FUNC-INF-013, R-FUNC-PKG-002, R-FUNC-PKG-005, R-FUNC-PKG-012, R-FUNC-PKG-013, R-FUNC-INF-001, R-FUNC-INF-005, R-FUNC-INF-007–011, R-BUILD-002, R-OBS-002, R-COMP-002, R-COMP-003, R-ML-001
- **Representation:** `src/` of a Python package run. **T** = rendered template, **C** = copied input. The code every package shares is the library `servemi_inference_runtime` (MVP-D-050), which the package imports and doesn't contain.

```
src/
├── pyproject.toml                  T  hatchling; name, version, license = metadata.license (PEP 639),
│                                      requires-python, dependencies, [pinned] and [test] extras, script <pkg>
├── README.md                       T  install, usage, exit codes, tested combination, model card
└── src/<mod>/
    ├── __init__.py                 T  Model, a plain class whose __init__, predict and predict_batch (the batched or the
    │                                  per-item form only) write out their steps; answer(); re-exports Config and the IO classes
    ├── cli.py                      T  the command line with argparse: its config flags listed, each command's steps written out
    ├── __main__.py                 T  python -m <mod> runs cli.main
    ├── _schema.py                  T  the IO models (strict; each tensor or table annotation inline, e.g. `features:
    │                                  Annotated[np.ndarray, Tensor("float32", (4,), batch=False, casting="safe")]`), records,
    │                                  ArtifactPaths, InferenceArgs, Request/Response models (MVP-D-057)
    ├── _config.py                T  Config (the package's name, version and prefix as defaults) and the inference-args class
    ├── _artifacts.json             T  artifact manifest (MVP-V-013)
    ├── _model/                     C  the workspace's code/, imports rewritten (MVP-V-009)
    ├── _bundled/                   C  bundled artifacts
    ├── _examples/                  C  example files, plus examples.json (the spec's examples)
    ├── _servemi/                   C  spec.yaml, package-config.yaml, pylock.toml, spec-provenance.yaml,
    │                                  package-config-provenance.yaml; build.json (servemi_version and the 3 hashes)
    └── tests/                      T  `__init__.py` and `test_examples.py`: one pytest test per example, calling test()
```

**The runtime library** (`servemi_inference_runtime`, MVP-D-050) holds functions the generated code calls by name (MVP-D-054): `model` (`config_from`, `check_artifacts`, `fetch_artifacts`, `loading_model`, `model_errors`, `outputs_from`, `metadata`, `version_text`), `predict` (the batching helpers and `run_json`), `cli` (the helpers of the generated `cli.py`, MVP-D-055: an `ArgumentParser` whose usage errors exit 2, `configure`, `config_flags`, `read_request`, `artifact_replacements`, `own_stdout`, `fail`), `serve` (MVP-V-010), `artifacts` (MVP-V-013), `config` (MVP-V-006), `codec_json` (the JSON forms, MVP-V-012), `tensor` and `table` (the IO field types `Tensor`, `Dim` and `Table`, which check in-memory values and hand their JSON values to `codec_json`), `wire` (errors, `Base64Bytes`) (MVP-D-015, MVP-D-057), `testing` (the `test` command) and `install_check` (R-FUNC-INF-013). A package requires it as `servemi-inference-runtime>=0.1.0` beyond the spec's dependencies; the runtime itself requires `servemi-spec` (for `yamlconf`), `pydantic>=2.9`, `pydantic-settings>=2.6`, `ruamel.yaml>=0.18`, `numpy>=1.26`, `pandas>=2.2.2` and `pandera>=0.27.0`, whatever the IO (no requirement depends on the spec). The `[test]` extra adds `pytest`.

**API** of `<mod>`:

```python
class Model:                                                 # the same names in every package (MVP-D-056)
    """<description> … (generated, R-INT-026)"""
    def __init__(self, config: Config | None = None, **fields: Any) -> None: ...
    @classmethod
    def from_env(cls, **fields: Any) -> Self: ...
    @classmethod
    def fetch(cls, config: Config | None = None, *,
              replacements: dict[str, Path] | None = None, **fields: Any) -> None: ...
    config: Config                                           # set by __init__
    def predict(self, inputs: Inputs, parameters: Params | None = None) -> Outputs: ...
    def predict_batch(self, inputs: InputsBatch, parameters: Params | None = None) -> OutputsBatch: ...
    def test(self) -> TestReport: ...                        # TestReport(passed: bool, results: list[ExampleResult])
    @classmethod
    def metadata(cls) -> dict[str, Any]: ...
    @classmethod
    def version_text(cls) -> str: ...
```

`__init__` reads, in this order: `config = runtime.config_from(Config, config, fields)`, `paths = runtime.check_artifacts(DIRECTORY, config)`, the inference arguments (with `device` when the spec's inference args have it), then inside `with runtime.loading_model(DIRECTORY, __name__):` the steps module's import (`from ._model import <steps> as steps`) and `steps.load(ArtifactPaths(**paths), InferenceArgs(**arguments))`. A per-item model's `predict` is `with runtime.model_errors():` around `preprocess` → model → `postprocess`, then `runtime.outputs_from(outputs, Outputs)`, and its `predict_batch` calls `predict` per item (`split_batch`, `join_items`); a batched model has the same steps in `predict_batch`, and its `predict` passes a batch of one. The module-level `answer(model, body, batch=…)` turns one request document into its response document (`runtime.run_json`); the command line, serve sessions and `test` use it.

`Params` exists even without parameters (an empty model). The IO classes hold in-memory values only: a tensor field is a numpy array and a table field a pandas data frame (one row for a single item), checked under `io.casting`; their `model_dump()` returns those values, and only the JSON codec writes the wire form (`model_dump(mode="json")`, `model_validate_json`). A `dict` passed where a generated class is expected raises `TypeError("predict takes Inputs, not dict; use Inputs(**d) or Inputs.model_validate(d)")`.

**CLI** (`cli.py`, `argparse`, MVP-D-055): `<pkg> predict [--batch] [--input-json PATH] [--input-file FIELD=PATH]…`, `<pkg> serve --stdio`, `<pkg> fetch [--artifact NAME=PATH]…`, `<pkg> test`, `<pkg> --version` (before any command; `<pkg> predict --version` is an unknown option); flags are spelled in full, never abbreviated (MVP-D-070); `--config FILE` (repeatable) and the config flags go before or after the command: a config flag is given once, on either side, and given twice (on one side or both) it fails naming both values, as two assignments of one path in one level do (MVP-V-006); every `--config` file is read, those before the command first, then those after it, later winning (R-FUNC-CFG-002; the parser keeps the values given after the command under names ending in `@after`, `runtime.cli.AFTER`, and `cli.config_flags` joins them). The config flags are listed in `cli.py`'s `CONFIG_FLAGS` with their help: `--device`, `--codec`, `--artifacts-dir`, `--artifact-sources`, `--log.level`, `--log.format`, `--env.reject-unknown`, and one `--inference-args.<name>` per inference argument of the spec but `device`; a value is YAML flow (`--artifact-sources "[a, b]"`), and an indexed flag (`--artifact-sources[0]`) is not accepted. A usage error exits 2. Exit codes are R-INT-021's (0–4). On failure `predict` still writes one JSON error document (MVP-V-012) to stdout, and stderr gets one `error:` line: the failure's message, or one line per item of an environment failure (MVP-D-032). `--version` prints:

```
servemi-model-knn-model 1.0.0
model: knn-model 1.0.0 (servemi_spec 0)
servemi 0.1.0; importer python 0.1.0; model revision git:3c1d2e0
spec sha256:5e8f…  package config sha256:a1b2…  lock sha256:77c0…
```

### MVP-V-009 Code generation rules
- **Viewpoint:** Patterns
- **Details:** vision D-003, D-004, D-008, D-029
- **Implements:** R-FUNC-PKG-002, R-FUNC-PKG-003, R-FUNC-PKG-013, R-COMP-001
- **Representation:**

- **The runtime** is a library (`servemi_inference_runtime`), tested like any code and not copied into packages (MVP-D-050); it never imports a generated module. The files that are still written into packages byte for byte (the REST app and session client under `_runtime/`, the MLflow steps module) start with `# SPDX-License-Identifier: MIT-0` (MVP-D-018).
- **Templates** are Jinja files under `templates/`, rendered with `StrictUndefined`, `keep_trailing_newline` and `trim_blocks`. Their licence header is a Jinja comment (`{# SPDX-License-Identifier: MIT-0 #}`), so rendered files carry none. Templates hold no logic beyond loops over the spec, the choice between a batched model's `predict` and a per-item one, and whether the model's inference arguments take `device` (`__init__.py.j2` then passes the config's device in); anything computed (class names, annotations, JSON Schema, the steps module's import path) is computed in Python and passed in. *Revised in MVP-D-054: `__init__.py.j2` also has one macro, `call_model`, which writes the preprocess → model → postprocess call once for both choices.*
- **Ruff:** the pinned ruff is the workspace's dev dependency (`ruff==<x.y.z>`, bumped deliberately). CI generates every reference package and runs `ruff format --check` and `ruff check` with `tests/e2e/ruff-generated.toml` (line length 100, rules `E,F,I,UP,B`), excluding the copied user files in `_model/`; the steps module `_model/_servemi_steps.py` is generated and is checked. Generation itself never runs ruff.
- **Import rewriting** (MVP-D-017): in every `.py` file copied into `_model/`, an import of one of the code directory's top-level modules or packages is rewritten to an absolute import under `<mod>._model`, on the same line, so line numbers stay:

| In the user's code | In `_model/` |
|--------------------|--------------|
| `from knn.util import f` | `from <mod>._model.knn.util import f` |
| `import knn` | `from <mod>._model import knn` |
| `import knn.util as u` | `from <mod>._model.knn import util as u` |
| `import knn.util` | `import <mod>._model.knn.util; from <mod>._model import knn` |

Relative imports and imports of other modules are left alone. The rewriter edits source text at the positions `ast` reports; string-based imports (`importlib.import_module("knn.x")`) are not rewritten.

### MVP-V-010 Serve-session protocol
- **Viewpoint:** Interface + State dynamics + Concurrency
- **Details:** vision V-007, D-046, D-047
- **Implements:** R-FUNC-INF-002, R-FUNC-INF-003, R-REL-001, R-REL-004, R-PERF-001, R-POC-001
- **Representation:** every frame, in both directions, is one ASCII header line and a body (MVP-D-016):

```
<type> <media-type> <length>\n<body: length bytes>
```

| Direction | Type | Body |
|-----------|------|------|
| server → client | `ready` | `{"wire_format": "1", "package": "<pkg>", "version": "<v>", "metadata": {…}}`, where `metadata` is what `--version` shows, as the wrapper's `metadata()` gives it (MVP-D-037). The package reads it (`Model.metadata()`) before the session starts, so if its `_servemi/` sidecars can't be read the session exits with no frame at all, which the REST client treats as `failed` (MVP-D-054). |
| client → server | `predict`, `predict_batch` | a request, single or batch form (MVP-V-012) |
| server → client | `result` | a response, same form as the request |
| server → client | `error` | an error document; after a load error, the server exits with 3 or 4 (1 for an internal failure) |

One response per request, in order; a malformed header is answered with an `error` frame and the session exits with 2. On EOF at a frame boundary the server exits 0. The server, at start: duplicates fd 1 for frames, points fd 1 at fd 2 and `sys.stdout` at `sys.stderr`, then calls `prctl(PR_SET_PDEATHSIG, SIGTERM)` and exits if its parent already changed. The client (`servemi_package_rest/_runtime/session.py`, also used by the tests) starts the process with `stdin`/`stdout` pipes, reads stderr on a thread into its own log, and turns EOF on stdout into `SessionExited(returncode)` ("serve session exited (code n)").

### MVP-V-011 `servemi package test` and `test-result.yaml`
- **Viewpoint:** Interaction + Information
- **Details:** vision D-036
- **Implements:** R-FUNC-PKG-016, R-FUNC-PKG-018, R-FUNC-REPO-005
- **Representation:**

Before installing, the run's `package-config.yaml` is checked against its integrity block (R-FUNC-CFG-004). For a **wheel**: a temporary directory; `uv venv --python <target> venv`; install from the run's `pylock.toml` (MVP-D-019), then `uv pip install --no-deps <wheel>` (`uv venv --python` takes the lock's major and minor version, since uv fetches the interpreter when it has none); `venv/bin/<pkg> fetch` with a fresh `--artifacts-dir` and ServeMI's artifact cache as `artifact_sources` (MVP-D-014); `venv/bin/<pkg> test`, whose `PASS <name>`/`FAIL <name>` lines and exit code give the result. For a **deb**: `docker run --rm ubuntu:24.04` with the run's `dist/` mounted, `apt-get install -y /dist/<pkg>_<debversion>_amd64.deb` with `SERVEMI_DEB_WHEELS=/dist` (MVP-D-021), then `<pkg> test`; for a REST deb, the model deb and the REST deb, then the REST test client against `/health` and `/predict`. No container runtime: exit 4, "not tested: no container runtime". MVP-D-036 gives the container's mounts and the config it is given.

`test-result.yaml` in the run that holds the distributable; a new test replaces the entry for the same file:

```yaml
results:
  - distributable: knn_model-1.0.0-py3-none-any.whl
    sha256: …
    status: passed                    # passed | failed | not-tested
    reason: null                      # e.g. "no cuda hardware", "no container runtime"
    tested_at: 2026-11-26T10:20:00Z
    servemi_version: 0.1.0
    environment: {python: 3.12.7, platform: linux-x86_64, uv: 0.9.2}
    examples:
      - {name: first, status: passed}
```

Exit codes: 0 passed, 3 failed, 4 not tested. A wheel is *not tested* when its environment can't be created or `fetch` fails, and a `.deb` given to the Python packager is *not tested* too; a package whose `test` exits other than 0 or 3 is *not tested*, with its last stderr line as the reason. `servemi package test <file>` finds the run from the file (`<run>/dist/<file>`), reads the packager's name from `package-config-provenance.yaml` and prints `<file>: <status>` and one line per example. `import-and-package` runs import, package and this test for every distributable, and exits with the first non-zero code.

### MVP-V-012 Wire format, version 1
- **Viewpoint:** Interface
- **Details:** vision D-014, D-015, D-047, MVP-D-057
- **Implements:** R-INT-023, R-FUNC-INF-004, R-FUNC-SPEC-007, R-FUNC-SPEC-014–018
- **Representation:** JSON documents; the page `docs/guide/reference/wire-format.md` is the specification, with this content. The forms copy the libraries' own, as a reference that ServeMI's JSON codec (`servemi_inference_runtime.codec_json`) implements itself, so the format doesn't change with the library versions in a model's environment (MVP-D-057): numpydantic 2.0.1's round-trip form for tensors, Pandera 0.36.0's `to_format="dict"` records for tables, pydantic's JSON for the rest. The wire format is the text interfaces' (the CLI's `predict`, serve sessions, the examples `test` reads, REST); the package's Python API holds in-memory values and has no wire form of its own.

```json
{"inputs": {"features": {"type": "numpy", "dtype": "float32", "shape": [4], "value": [5.1, 3.5, 1.4, 0.2]}},
 "parameters": {"top_k": 1}}
```

| Value | Single item | Batch of n |
|-------|-------------|------------|
| tensor | `{"type": "numpy", "dtype", "shape", "value"}`, `value` nested as `shape` says (one element when `shape` is empty) | the same, with `shape` starting with `n` and `value` one level deeper |
| table | one row object `{"age": 31, "city": "Oslo"}` | a list of n row objects |
| python | the value | a list of n values |

- `parameters` may be left out when every parameter has a default; it is never batched. Every input of a batch has the same n, else `inputs: batch sizes differ (features: 3, rows: 2)`.
- A request may carry `"wire_format": "1"`; any other value fails. Responses are `{"outputs": {…}}`.
- Floats that aren't finite are the strings `"NaN"`, `"Infinity"`, `"-Infinity"`; `bytes` are standard base64 with padding; `datetime` is ISO 8601 with an offset, `date` and `time` ISO 8601.
- Unknown keys fail. An error document: `{"error": {"code": "<code>", "message": "<text>", "errors": [{"path": "inputs.features.shape[0]", "message": "expected 4, got 3"}]}}` with `code` ∈ `invalid_input`, `model_error`, `environment_error`, `internal_error` (exit codes 2, 3, 4, 1; REST 422, 500, 503, 500).

The JSON Schema export (`servemi_spec.export_json_schema(spec, form="single"|"batch")`, draft 2020-12) describes exactly these documents.

### MVP-V-013 Artifact manifest and `fetch`
- **Viewpoint:** Information + Interaction
- **Details:** vision D-049
- **Implements:** R-FUNC-INF-007, R-FUNC-INF-008, R-FUNC-INF-011, R-FUNC-INF-014, R-SEC-001, R-REL-002, R-REL-003
- **Representation:** `_artifacts.json` (named `_manifest.json` until MVP-D-054):

```json
{"artifacts": {
  "weights": {"kind": "file", "filename": "weights.npy", "sha256": "…", "size": 6400,
              "sources": ["https://example.org/knn/v1/weights.npy",
                          "file:///home/ada/.local/share/servemi/archive/artifacts/sha256/…"]},
  "labels": {"kind": "bundled", "path": "_bundled/labels.json", "sha256": "…", "size": 210},
  "mlflow_model": {"kind": "group", "files": {"MLmodel": {"sha256": "…", "size": 512, "sources": ["…"]}}}}}
```

On disk: a file artifact at `<artifacts_dir>/<name>/<filename>`, a group at `<artifacts_dir>/<name>/<relative path>`; `artifact_paths` receives the file's path, the group's directory, or the bundled file inside the installed package. `fetch`, per file: present with a matching sha256 → done; else for each source in order (`artifact_sources` prefixes, then the manifest's) download to `<file>.part`, verify, rename, stop at the first that verifies, logging each move to a later source at warning level. `--artifact NAME=PATH` copies a local file (or, for a group, a directory) after verifying it. The constructor verifies every artifact's sha256 before calling `load`, every time. Sources may be `https://`, `file://` or loopback `http://` (MVP-D-008); any other scheme fails with "<scheme> sources are not implemented yet".

### MVP-V-014 Debian package
- **Viewpoint:** Deployment
- **Details:** vision V-008, D-031, D-038, D-039
- **Implements:** R-FUNC-PKG-004, R-FUNC-PKG-007, R-FUNC-PKG-017
- **Representation:** `src/deb/` of a deb run is the package tree, built with `dpkg-deb --build --root-owner-group` into `dist/<pkg>_<debversion>_amd64.deb` (`debversion`: the PEP 440 version with pre-releases as `~rc1`).

```
DEBIAN/control          Package, Version, Architecture: amd64, Maintainer, Depends: ca-certificates, curl,
                        Description (supported interfaces: CLI and serve sessions, R-FUNC-PKG-017)
DEBIAN/postinst  prerm  postrm
opt/<pkg>/share/pylock.toml, opt/<pkg>/share/install.env   # lock; package source, uv version and sha256, Python version
usr/share/doc/<pkg>/copyright, README.md                   # metadata.license only (R-COMP-002)
```

Paths below use the default `deb.install_root`, `/opt/<pkg>`; a configured one replaces it everywhere.

`postinst configure`, safe to re-run: download the pinned uv release into `/opt/<pkg>/bin/uv` and check its sha256 (MVP-D-020); remove `/opt/<pkg>/python` and run `uv python install <target> --install-dir /opt/<pkg>/python --no-bin`, giving the package its own private interpreter (no venv: pip ignores PEP 668 markers inside virtual environments); install the lock into it with `uv pip install --python <interpreter> --break-system-packages`, then `<pkg>==<version>` with `--no-deps` from the package source (or from `$SERVEMI_DEB_WHEELS`); write `EXTERNALLY-MANAGED` into the interpreter's stdlib directory (`sysconfig.get_path("stdlib")`), replacing the marker uv puts there, whose message says only that uv manages the interpreter; write `/etc/<pkg>/config.yaml` (`artifacts_dir: /opt/<pkg>/artifacts`) only if it is absent; run `<pkg> fetch`; link `/usr/bin/<pkg>`. `postrm remove` deletes `/opt/<pkg>` and the link; `postrm purge` also deletes `/etc/<pkg>`. The files are written by `servemi_package_deb.tree` from the templates in `templates/`; MVP-D-036 gives the details.

### MVP-V-015 REST package
- **Viewpoint:** Composition + Interface
- **Details:** vision V-008, D-042, D-046
- **Implements:** R-FUNC-PKG-009, R-INT-024, R-SEC-003, R-FUNC-INF-004, R-FUNC-INF-005, R-OBS-002
- **Representation:** a REST run's `dist/` holds the model wheel, the model deb and `<rest>_<debversion>_amd64.deb` (MVP-D-022). The REST deb `Depends: <pkg> (= <debversion>), ca-certificates, curl`, has its own private interpreter under `/opt/<rest>/python/`, set up as the model deb's (MVP-V-014) from `pylock.rest.toml` (FastAPI, uvicorn and `servemi-inference-runtime` with its requirements, never the model's dependencies), and ships its app code under `/opt/<rest>/app/`: `app.py` (R), `_schema.py` (T, the same template as the model package), `_config.py` (T, the REST config class), `__init__.py` and `__main__.py`, and `session.py` (R), importing its configuration, wire and codec code from the runtime; the REST packager is `servemi_package_rest` (a subclass of the deb packager, MVP-D-037). Its config fields are loaded like a package's (MVP-V-006, MVP-D-025), unknown `<REST_PREFIX>__…` variables included. It installs `<rest>.service` (systemd) without enabling it, and `/usr/bin/<rest>` (runs the server in the foreground).

Config (`<REST_PREFIX>__…`, `rest.env_prefix`, `/etc/<rest>/config.yaml`): `host` (`127.0.0.1`), `port` (`8000`), `model_command` (`["/usr/bin/<pkg>", "serve", "--stdio"]`), `log.*`. At start-up the session is started in the background; until the `ready` frame, `/health` and the predict routes answer 503. An `asyncio.Lock` serialises requests, and one worker thread does everything with the session (MVP-D-037). `GET /metadata` returns the `metadata` of the `ready` frame. If the session exits, the request gets 503 (`environment_error`, the exit code in the message) and the next request starts a new session. Validation errors are returned as the wire error document with status 422, replacing FastAPI's default body.

### MVP-V-016 Archive
- **Viewpoint:** Information + Interface
- **Details:** vision D-050
- **Implements:** R-FUNC-REPO-005, R-FUNC-REPO-006
- **Representation:**

```
<archive>/
├── simple/index.html, simple/<pkg>/index.html   # PEP 503, links carry #sha256=
├── simple/<pkg>/<wheel>
├── apt/Packages, apt/Packages.gz, apt/<deb>      # flat repository, unsigned (deb [trusted=yes] file:<archive>/apt ./)
├── artifacts/sha256/<hash>
├── results/<distributable>.test-result.yaml       # the entry that allowed publishing it
└── .server/compose.yaml, .server/nginx.conf       # written by `servemi-archive serve`
```

`servemi-archive serve` writes a compose file running the `nginx:stable-alpine` image with the archive mounted read-only. Publishing downloads an upstream artifact it doesn't hold with a 60-second timeout per request.

`servemi-archive publish <distributable>… [--archive DIR]` reads `test-result.yaml` from the run holding each distributable, checks that run's `package-config.yaml` against its integrity block, refuses one without a `passed` entry whose sha256 matches ("not published: knn_model-1.0.0-py3-none-any.whl has no passing test result"), refuses a package whose spec artifacts have development sources (MVP-D-008; the `file://` mirror URL of a local target archive is not one), copies every upstream artifact into `artifacts/sha256/` (verifying first, skipping hashes already there), then the distributable, then rewrites the indexes. `Packages` is written by ServeMI from each deb's control file (`dpkg-deb --field`), with no `dpkg-dev` dependency, with `Filename`, `Size` and `SHA256`; `Packages.gz` and a `Release` that lists both come with it. A deb is published like a wheel and its checks apply to the run's wheel too: its artifacts are the ones the deb's postinst fetches (MVP-D-036). `servemi-archive serve [--port 8080]` writes the compose file (nginx, read-only bind mount, dotfiles denied) and prints `docker compose -f <archive>/.server/compose.yaml up -d`.

### MVP-V-017 CI and release
- **Viewpoint:** Deployment
- **Details:** vision D-007, D-021
- **Implements:** R-BUILD-001, R-MAINT-001, R-MAINT-002, R-MAINT-003, R-PORT-001, R-PORT-002, R-COST-001, R-CM-001, R-CM-003, R-COMP-001
- **Representation:** GitHub Actions on `ubuntu-24.04`:

| Workflow | Trigger | Jobs |
|----------|---------|------|
| `ci.yml` | push to `main`, pull request | one job per CPython 3.11–3.15: the checks (ruff, `scripts/check_spdx.py`, `scripts/check_versions.py`, `scripts/gen_docs.py --check`), every distribution's tests one at a time, `tests/e2e` (with its generated-code ruff check), Sybil over `docs/guide/`, and on 3.12 `mkdocs build --strict`; `determinism` (`scripts/ci_checks.py digest` on two runners, then a job compares the `source_hash` lines, R-FUNC-PKG-003: the hash covers every file of `src/` except the sidecars and `_servemi/build.json`, so it is the file-by-file comparison in one line) and `offline` (`scripts/ci_checks.py offline`: install the wheel, `fetch`, then `predict`, `test` and `serve --stdio` under `sudo unshare --net`, R-REL-003) |
| `release.yml` | tag `v*` | `build` (`scripts/check_versions.py --tag`, then `uv build` of every distribution) and `publish` (PyPI trusted publishing, environment `pypi`, skipping files PyPI already holds: 0.1.0 was uploaded by hand, MVP-D-070) |

The repository is <https://github.com/jasonjooste/servemi>, which each distribution's `[project.urls]` names. Versions: each distribution's `pyproject.toml` holds the same static version and pins its siblings with `==`; `scripts/check_versions.py` checks that, and with `--tag` that the tag and the top `CHANGELOG.md` entry agree; `CHANGELOG.md` follows Keep a Changelog.

## 4. Decisions

### Conventions

#### MVP-D-001 Phase-local IDs carry the phase prefix
- **Implements:** — (a documentation convention)
- **Context:** CONTRIBUTING.md requires decision and requirement IDs that are never reused. A phase's own constraints, assumptions, views, decisions and open questions need IDs that can't collide with the vision's.
- **Options:** (a) continue the vision's `D-nnn` sequence; (b) prefix every phase-local ID with the phase (`MVP-D-001`, `MVP-V-001`, `MVP-OPEN-001`, `MVP-CON-1`, `MVP-A1`).
- **Outcome:** (b). Numbers stay small, an ID says which document it lives in, and a vision change never has to skip numbers taken by a phase.

#### MVP-D-002 Repository layout and where the shared code lives
- **Implements:** R-INST-001, R-REUSE-001, R-COMP-001
- **Context:** Code that packages share must be reachable without a packager, because `servemi` itself installs without one (R-INST-001), and both need the strict YAML loader and merge rule.
- **Options:** for the shared config code: (a) in `servemi-package-python`, with `servemi` depending on it; (b) in `servemi-spec`, as a standalone MIT-0 module both use; (c) two copies kept in sync. For the layout: distributions at the root; under `distributions/`.
- **Outcome:** (b), under `distributions/` (MVP-V-001). `servemi-spec` already owns YAML loading (vision V-002), so `yamlconf.py` lives there; the rest of what generated packages share is `servemi-inference-runtime` (*revised in MVP-D-050: it was copied runtime files in `servemi-package-python`, and the JSON codec in `servemi-codecs`*), the session client in `servemi-package-rest`.

#### MVP-D-003 YAML: ruamel.yaml, YAML 1.2, strict
- **Implements:** R-FUNC-SPEC-001, R-FUNC-IMP-010
- **Context:** Spec and config files must reject duplicate keys and unknown tags and support `!replace`. YAML 1.1 loaders read `1e-2` as a string and `no` as `false`.
- **Options:** (a) PyYAML with a custom loader; (b) ruamel.yaml in its safe, pure YAML 1.2 mode; (c) strictyaml.
- **Outcome:** (b): YAML 1.2 core schema (no timestamps, no `yes`/`no` booleans), duplicate keys rejected natively, one registered constructor for `!replace`. Generated packages depend on it too. (c) has no tags and its own schema language.

### Spec

#### MVP-D-004 The exact python-kind keyword set; records are closed
- **Implements:** R-FUNC-SPEC-016, R-FUNC-SPEC-017
- **Context:** Vision D-012 leaves the exact keyword list to this phase, with the invariant that a generated model's exported schema equals the stored one. pydantic's export also uses `properties`, `required`, `minItems`/`maxItems` (tuples, length limits), `additionalProperties` (closed models, `dict[str, T]`), `exclusiveMinimum`/`exclusiveMaximum` (`gt`, `lt`) and `title`.
- **Options:** (a) the vision's list exactly, rejecting dicts, tuples and strict bounds; (b) the vision's list plus the keywords pydantic needs for tuples, dicts, closed records and strict bounds, without titles; (c) whatever pydantic emits.
- **Outcome:** (b). Allowed: `type` (`string integer number boolean null array object`), `properties`, `required`, `additionalProperties`, `items`, `prefixItems`, `minItems`, `maxItems`, `anyOf`, `enum`, `const`, `minimum`, `maximum`, `exclusiveMinimum`, `exclusiveMaximum`, `minLength`, `maxLength`, `pattern`, `format` (`date-time`, `date`, `time`), `contentEncoding` (`base64`), `$defs`, `$ref` (`#/$defs/<Name>` only), `default`, `description`. An object either has `properties` and `additionalProperties: false` (a record), or no `properties` and `additionalProperties: <schema>` (a map with string keys); `additionalProperties: true` is rejected. `title` is never stored: the round-trip comparison uses a schema generator that drops titles. `bytes` fields carry `{type: string, contentEncoding: base64}` through `WithJsonSchema`, since pydantic's own export differs. Everything else (`oneOf`, `allOf`, `not`, `patternProperties`, `multipleOf`, other formats) is rejected, naming the field and the keyword. Vision D-012 and R-FUNC-SPEC-016 record the additions.
- **Revisit:** when a real model needs a rejected keyword.

#### MVP-D-005 Names: snake_case identifiers; columns free
- **Implements:** R-FUNC-SPEC-004, R-FUNC-SPEC-015, R-FUNC-IMP-012, R-INT-005
- **Context:** Input, output, parameter, inference-arg and artifact names become Python attributes, wire keys, env var segments and flag segments. Env vars are case-insensitive in practice and use `__` as the separator. MLflow column names are often free text ("sepal length (cm)").
- **Options:** (a) any Python identifier that isn't a keyword; (b) lowercase snake_case without `__`, not a keyword; (c) (b) for fields, any string for table columns, carried through aliases.
- **Outcome:** (c): `^[a-z][a-z0-9]*(_[a-z0-9]+)*$`, not a Python keyword, for every name that becomes an attribute or a path segment; table columns are any non-empty string, mapped through pydantic and Pandera aliases. A column whose name isn't such an identifier can only be set from config files, not from env vars or flags. For an MLflow name that breaks the rule, the importer's default for the input, output or parameter name is a valid one (`input-ids` → `input_ids`), logged like any default, and the steps module maps it back to the MLflow name. *Revised in MVP-D-035: the default can't be overridden in the MVP, since a config level can't rename a field.*

#### MVP-D-006 Integrity over the loaded data, with JCS
- **Implements:** R-FUNC-SPEC-019, R-FUNC-CFG-004
- **Context:** `integrity.spec` must ignore comments and formatting and catch every value change, and stay stable when a later minor version adds an optional field.
- **Options:** for what is hashed: (a) the model dump of `Spec`; (b) the YAML data as loaded. For the serialisation: (i) `json.dumps(sort_keys=True)`; (ii) JCS (the `rfc8785` package).
- **Outcome:** (b) with (ii): the sha256 of the JCS of the loaded mapping without `integrity`. (a) would change every old spec's hash when a field with a default is added. JCS fixes number formatting, so `1.0` and `1` hash the same. The package config's `integrity.package_config` works the same way. `spec validate` and `servemi package` also check every bundled and example file against its sha256 in the workspace.

#### MVP-D-007 Spec Python ranges start at 3.11
- **Implements:** R-FUNC-SPEC-008, R-FUNC-PKG-005, R-PORT-002
- **Context:** The spec's Python range becomes the wheel's `requires-python`, so it must be true of the package, and the runtime files use 3.11 features. ServeMI supports the CPythons not end-of-life at the MVP release: 3.11 to 3.15.
- **Options:** (a) accept any range admitting a non-EOL CPython and intersect it with `>=3.11` in the wheel; (b) reject ranges that admit anything below 3.11; (c) support 3.10 in the runtime files.
- **Outcome:** (b): one range everywhere, no silent narrowing. An MLflow model logged with 3.10 gets the suggestion `>=3.11`.
- **Revisit:** at each new CPython release and end-of-life (the floor moves with the oldest supported version).

#### MVP-D-008 Loopback `http://` sources count as development sources
- **Implements:** R-FUNC-SPEC-009, R-FUNC-IMP-020, R-FUNC-INF-014
- **Context:** MLflow tracking servers used in development (and the SRS test of `runs:/`) serve artifacts over `http://localhost`, but the spec accepts only `https://` and local sources.
- **Options:** (a) reject them, so `runs:/` only works with HTTPS servers; (b) accept `http://` to loopback hosts as development sources, like `file://`; (c) accept any `http://`.
- **Outcome:** (b): `servemi package` warns that the package is for development only and `servemi-archive` refuses it, as for local sources, and `fetch` accepts such sources. Vision R-FUNC-SPEC-009, R-FUNC-INF-014 and D-049 record the revision. (c) would let unverified-transport sources into published packages; the checksums would still catch tampering, but nothing would ever push porters towards stable HTTPS URLs.

#### MVP-D-028 Validation details of the spec library
- **Implements:** R-FUNC-SPEC-002, R-FUNC-SPEC-004, R-FUNC-SPEC-008, R-FUNC-SPEC-009, R-FUNC-SPEC-012, R-FUNC-SPEC-016, R-FUNC-SPEC-018, R-FUNC-SPEC-019, R-INT-004
- **Context:** MVP-V-002 and MVP-D-004 fix the schema but leave open what a validator has to decide: how far values are checked at load time, what the subset's keywords may be combined with, what the integrity hash covers, and what an error line looks like. The corpus of invalid specs (R-FUNC-SPEC-002) needs a definite answer for each.
- **Options:** for **values**: (a) check only structure and leave example and default values to `test`; (b) check defaults and inline example values against the exported JSON Schema when the spec loads, with ServeMI's own small validator; (c) the same with `jsonschema` as a dependency of `servemi-spec`. For **python-kind schemas**: (i) check only the keyword list; (ii) also check how keywords combine, so that every accepted schema has exactly one pydantic annotation. For **dependencies**: (A) require a version range on each, as the vision says; (B) accept a bare name, as the lock freezes it. For **devices**: any value but `cpu` is "arrives in P3"; only the classes the vision names (`cuda`) are, and anything else is unknown. For **errors**: pydantic's own text; one ServeMI format.
- **Outcome:** (b), (ii), (A), the split for devices and one format. In detail:
  - **Values.** Every `default` (a parameter's, an inference arg's, a record property's) and every inline example value is checked against the exported schema of its field by `servemi_spec.jsonvalid`, which knows only the keywords ServeMI uses; the test suite checks it against `jsonschema` on every corpus example. A tensor's `value` must also nest exactly as its `shape` says (`check_tensor_value`; *revised in MVP-D-057: it was a flat `data` holding as many items as `shape`*). A file reference is `{file, sha256}` and nothing else, with `file` under `examples/` and a suffix that fits the kind (R-FUNC-SPEC-012). A spec whose example breaks its own IO schema is rejected, so `test` never meets one. (a) would let a stale example pass import; (c) adds a dependency to a library meant to be light (R-REUSE-001).
  - **Export.** A batch of a table or python-kind field has `minItems: 1`, like a tensor's batch dimension (MVP-D-032). Integer tensor data is bounded by its dtype (`uint8` is 0 to 255, and so on); a float is a number or one of the strings `NaN`, `Infinity`, `-Infinity`; a scalar tensor's `shape` is an empty list; a batch adds a leading integer of at least 1 to `shape`; every column of a row is required, a nullable one may be `null`.
  - **Python-kind combinations.** The keyword must fit the type (`minimum` needs `integer` or `number`, `minLength` needs `string`, and so on); an array has `items` or `prefixItems` (a tuple, with `minItems` and `maxItems` equal to its length); an object is a record (`properties` with `additionalProperties: false`) or a map (`additionalProperties: <schema>`), and a record only appears in `$defs`; `$ref` and `anyOf` stand alone beside `default` and `description`; `enum` and `const` hold strings, integers or booleans; and a record property either is in `required` or has a `default`, as pydantic exports it. `default` is allowed only on a record property, a parameter or an inference arg. Property names are identifiers that aren't keywords; one that would shadow a `BaseModel` attribute gets an alias in the generated class. `$defs` entries are named like classes, and the module holding them starts with `from __future__ import annotations` so records can refer to each other and to themselves.
  - **Dependencies.** Each needs a version range (R-FUNC-SPEC-008), so a bare name fails with the range to add; URLs, local versions, markers and `===` fail too, and a name may be listed once. The importers meet bare names in other formats' requirement lists (MLflow's `requirements.txt`) and make them a gap with a suggestion rather than accept them. The Python range is checked against every minor release from 2.7 to 3.10 and every supported one; a minor counts as admitted when the range admits any of its patch releases 0 to 99 or a late one (999), so `>=3.12.4,<3.12.6` admits 3.12.
  - **Devices.** `cuda` and `cuda:<n>` fail with "device class '<x>' arrives in P3 (expected cpu)"; any other value fails with "unknown device class '<x>' (expected cpu)".
  - **Artifacts.** The files of an artifact group can't be bundled in the MVP. The 50 MiB total counts the spec's bundled artifacts; `check_workspace` adds the example files, which fall under the same cap (R-FUNC-SPEC-012). `device` in the inference args is `{type: string}` with at most a description.
  - **Integrity.** `integrity.code` leaves out `__pycache__` directories, so an accidental import of the workspace's code doesn't break the check. `Spec.integrity` is optional in the model because import validates before it signs; `servemi_spec.check_workspace` and every packaging command require and verify it. A signed workspace is also checked for every bundled and example file, their sizes and the 50 MiB total.
  - **Errors.** `<field path>: <message>`, plus `(expected …)` where a type or value is known, one line per problem and all at once; the version error stands alone and first. Names such as union branches never appear in the path.
  - **`PartialSpec`.** The three IO kinds are merged into one model whose fields are the union of theirs, since a level may set a key before another level supplies `kind`.
- **Revisit:** if a real model's example is rejected for a reason the validator gets wrong; if `jsonvalid` and `jsonschema` ever disagree on a corpus example; if bare dependency names turn out to be the usual case in real MLflow models (feature 9).

### Import

#### MVP-D-009 The steps module: `_servemi_steps.py`, `(args, kwargs)` in, a mapping out
- **Implements:** R-FUNC-IMP-003, R-FUNC-SPEC-007, R-FUNC-SPEC-010
- **Context:** Vision D-028 fixes the three functions and leaves names and exact signatures to this phase. The steps module is written at import, before the generated `Inputs` and `Outputs` classes exist, so it can't import them.
- **Options:** for the file name: `_steps.py`; `_servemi_steps.py`. For `preprocess`'s return: the callable's single argument; `(args, kwargs)`. For `postprocess`'s return: a generated `Outputs` instance; a mapping of output name to value, validated by the pipeline.
- **Outcome:** `code/_servemi_steps.py` (a name that can't clash with user code), with:

```python
def load(artifact_paths, inference_args) -> Callable[..., Any]: ...
def preprocess(inputs, parameters) -> tuple[tuple[Any, ...], dict[str, Any]]: ...   # args, kwargs for the callable
def postprocess(raw) -> Mapping[str, Any]: ...                                     # output name → value
```

The pipeline calls `fn(*args, **kwargs)` and validates `postprocess`'s mapping into `Outputs` (or `OutputsBatch`). With `io.batched: false` the pipeline calls `preprocess`, the callable and `postprocess` per item (`load` runs once, in the constructor); with `true` it passes the batch forms. For a pure-Python model, `load` constructs the user's class and returns its bound `predict`; `preprocess` passes named arguments or builds the user's inputs and parameters classes with `model_validate(…, from_attributes=True)`; `postprocess` turns a pydantic return into its fields, wraps a single value as `{"predictions": raw}`, and passes a `dict` on. The module starts with a "generated by servemi import; rewritten by every import" comment and has no SPDX header (the MLflow importer's is the exception, MVP-D-035) (MVP-D-018).

#### MVP-D-010 Pure-Python extraction: griffe resolves, ServeMI's whitelist maps
- **Implements:** R-FUNC-IMP-004, R-FUNC-IMP-006, R-FUNC-IMP-019, R-SEC-002
- **Context:** Import must extract IO, parameters, inference args and artifact names from the user's annotations without running the code (R-FUNC-IMP-004, vision D-023), so pydantic's `model_json_schema()` can't be called on the user's classes. `servemi` also runs in its own tool environment, without the model's dependencies. Reading annotations statically means resolving names across modules, aliases, re-exports, inheritance and module-level constants before any of them can be mapped onto the spec, and that resolution is most of the work and most of the risk.
- **Options:**
  - (a) a hand-written `ast` resolver over a whitelist of annotation forms: no dependency, but ServeMI owns a small type checker, and to stay within CON-5 it would accept only literals and direct annotations, which real research code soon exceeds;
  - (b) import the code in a subprocess, in a throwaway uv environment built from the spec's dependencies, and ask pydantic: exact semantics and little code, but it changes R-FUNC-IMP-004 and D-023, needs the dependencies before extraction, builds an environment (torch included) per import, runs module-level side effects, and doesn't work offline;
  - (c) no extraction from code: the porter states the IO in config, and import only checks that the code's names fit: simplest, but a typed class has to be retyped in YAML and R-FUNC-IMP-019 shrinks to a check;
  - (d) a static-analysis library, [griffe](https://mkdocstrings.github.io/griffe/), for name resolution, plus ServeMI's whitelist for meaning;
  - for when extraction fails on code that is fine: (i) a fatal error for any annotation that can't be read, as above; (ii) a per-field skip list (`importer.skip_extraction: [<path>…]`), which a porter can only fill after a failed import has named the paths; (iii) an unreadable annotation is a gap, filled from config like any missing field; (iv) an importer setting that turns off reading annotations altogether;
  - also considered: a safety net in the generated package, comparing each user class's real `model_json_schema()` with the spec's stored schema when `load` runs, so that `test` and `servemi package test` catch a wrong extraction.
- **Outcome:** (d), with (iii) and (iv), without the safety net. `servemi` loads the code directory with griffe in static mode only (no inspection fallback, so nothing is imported). That gives classes with inherited members, aliases, re-exports and module-level constants resolved, and annotations as expressions with fully qualified paths. ServeMI maps qualified names onto spec fields through a whitelist: `int float str bool bytes None`, `datetime.datetime/date/time`, `list[T]`, `tuple[T, …]`, `dict[str, T]`, `typing.Optional`, `T | None`, `typing.Union`, `typing.Literal`, `typing.Annotated[T, pydantic.Field(…)]`, the user's `pydantic.BaseModel` subclasses (to `$defs` records, or to parameters, inference args, inputs or outputs where they sit), `numpydantic.NDArray[Shape["…"], <dtype>]` (to tensors), `pandera.typing.DataFrame[<DataFrameModel>]` with `Series[T]` and `pandera.Field(…)` (to tables), and `pathlib.Path` (in the artifact-paths class only, which may be a pydantic model or a `dataclasses.dataclass`). `Field(…)` keyword values must be literals or names that resolve to module-level literals. Two kinds of problem are kept apart:
  - **Unreadable → gap.** A missing annotation, a name griffe can't resolve, or a value that can't be read without running the code makes that field a gap, with the reason in the error and the suggested config ("`io.inputs.image`: annotation `ImageT` can't be read without running the code; set the field in a config file"). Automatic import still fails until a level fills it (R-FUNC-IMP-006).
  - **Unrepresentable → fail.** An annotation that resolves to something the spec can't express (a class that isn't a whitelisted form, a decorator from pydantic's validator family, a plain `dict` for parameters) fails, naming the file, line and field.

  The pure-Python importer's setting **`extract_io`** (default `true`; `--importer.extract-io false`, `importer: {extract_io: false}`) turns off reading annotations: griffe then reads only the call shape (the entry class, `predict`'s argument names, whether it takes `inputs` and `parameters`) and the artifact-paths field names, and every input, output, parameter and inference-arg schema is a gap, filled from config and the examples. Whenever the return annotation isn't read, the setting **`return_form`** (`model`, `value` or `dict`; no default) tells the steps module what `predict` returns, and is a gap until set. (i) let one odd annotation block a model whose porter could simply state the field; (ii) makes the porter learn which paths to list. (iii) brings forward part of P3's R-FUNC-IMP-018, so vision D-019 records it. griffe is a dependency of `servemi` only, never of generated packages. (a) would put a type checker in ServeMI; (b) changes two vision decisions and makes every pure-Python import build an environment; (c) gives up extraction. The safety net is left for later: a wrong extraction still shows up as a failing example in `test`, though less precisely.
- **Revisit:** if extraction from real models regularly disagrees with the code, or `extract_io: false` becomes common: first add the safety net, then look for something better, with (b) as the fallback; and with P3's wider range of signatures (R-FUNC-IMP-018).

#### MVP-D-011 MLflow: output forms, default names, groups
- **Implements:** R-FUNC-IMP-020
- **Context:** Vision D-023 leaves the list of output forms to this phase. `mlflow.pyfunc` returns different shapes for one signature depending on the flavour and the user's code.
- **Options:** for the list: as few forms as needed to convert every signature; one per Python type `predict` can return. For where the setting goes: an importer flag only; flag plus the suggested config (MVP-D-012).
- **Outcome:** the importer setting `output_form` takes `dataframe`, `series`, `ndarray`, `records` (a list of dicts), `list`, `dict` (name → array or list), `scalar` or `unknown` (default). Conversions:

| Spec output | Accepted forms |
|-------------|----------------|
| one table | `dataframe`, `records`, `dict` (columns) |
| one tensor | `ndarray`, `list`, `series`, `dataframe` (one column), `dict` (one key), `scalar` (shape `[]`) |
| one python list (unnamed single column) | `series`, `list`, `ndarray` (1-D), `dataframe` (one column), `dict` (one key) |
| several named outputs | `dict`, `dataframe` (one column per output) |

With a known form, `postprocess` checks the type and fails with "MLflow model returned <observed>, expected <form> (output_form)". With `unknown`, it detects the form from the returned type in the order of the table, converts it, and logs once per process "MLflow output form is unknown; observed '<form>'; set output_form: <form> to pin it". Unnamed inputs are named `data`; a bare output `predictions`. The model's files are one artifact group `mlflow_model`; a local directory gives `file://` sources, a tracking server its artifact URLs.

#### MVP-D-012 Importer config live in an `importer:` section
- **Implements:** R-FUNC-IMP-007, R-FUNC-IMP-009, R-FUNC-IMP-020
- **Context:** Vision D-023 leaves to this phase how importer config fields are given and whether re-import keeps them. They change the steps module (MLflow's `output_form`) or what is extracted (the pure-Python `entry`), so passing the suggested config back must reproduce them, but they are not spec fields.
- **Options:** (a) flags only; (b) ServeMI config (`~/.config/servemi/config.yaml`); (c) a reserved top-level `importer:` section in `--config` files, plus flags and `SERVEMI__IMPORTER__<FIELD>` env vars, recorded in the suggested config; (d) spec fields.
- **Outcome:** (c), with the same levels and origin markers as spec fields; the flags are field flags, `--importer.<setting>` (MVP-D-029). (b) would make a per-model choice ambient; (d) would put import's glue choices into the model's identity. `importer:` is the only key of a config file that is neither a spec field nor a ServeMI setting (MVP-D-029); its keys are the running importer's config, so the env var `SERVEMI__IMPORTER__ENTRY` and the file key `importer.entry` name the same setting, and a setting the running importer doesn't have fails.

#### MVP-D-013 ServeMI parses field-path flags itself
- **Implements:** R-INT-005, R-FUNC-IMP-010
- **Context:** Spec and package-config flags address data-keyed paths (`--io.inputs.features.shape[0]`), which a static config model can't declare, and must stay out of `--help`.
- **Options:** (a) pydantic-settings' CLI with `cli_ignore_unknown_args` and the leftovers parsed by hand; (b) a ServeMI parser that takes every `--<path> <value>` whose first segment is a document field before the command's own options are parsed; (c) a single `--set path=value` option.
- **Outcome:** (b). The command's options stay a pydantic-settings model through `CliApp` (vision D-030); the spec's and the package config's field-path flags never appear in `--help` (ServeMI's config and the running importer's are listed after the options, MVP-D-029). Values are YAML 1.2 flow (`--environment.devices "[cpu]"`). (c) was rejected by vision D-030.

#### MVP-D-014 One artifact cache layout everywhere
- **Implements:** R-FUNC-IMP-002, R-FUNC-PKG-016
- **Context:** Import downloads into a cache to extract and checksum (R-FUNC-IMP-002), and `servemi package test` must run `fetch` against a fresh directory without downloading large files again.
- **Options:** (a) `~/.cache/servemi/downloads/<sha256>`; (b) the archive mirror's layout, `~/.cache/servemi/artifacts/sha256/<hash>`, usable as an `artifact_sources` prefix.
- **Outcome:** (b). `servemi package test` passes `file://<cache_dir>/artifacts` (an absolute URL built from the `cache_dir` setting) as the first artifact source, so the test still downloads through `fetch` and verifies, but locally.

#### MVP-D-030 Details settled while building the import pipeline
- **Implements:** R-FUNC-IMP-002–007, R-FUNC-IMP-009, R-FUNC-IMP-010, R-FUNC-IMP-012–014, R-FUNC-IMP-019, R-FUNC-SPEC-010, R-FUNC-SPEC-012
- **Context:** MVP-V-005 fixes the stages. Building them left open where bundled and example files come from, how extraction can read the examples before the levels are merged, what the importer does with dimensions and python values an example shows but the code doesn't, how gaps are reported, how run names behave when old runs are pruned, and where import's messages go.
- **Options:** for the files: (a) next to the config file that names them; (b) in the model directory, at the path the spec gives; (c) a `--files` option. For the examples extraction reads: (i) every level but the extracted one, merged; (ii) only their `examples`. For a dimension an example shows and the code leaves open: a fixed size from the example; a gap with the example's size as a suggestion. For run names: the first free suffix; one past the highest in that second.
- **Outcome:**
  - **Files.** (b): a bundled artifact's `path` and an example's `file` name files in the model directory (`weights.bin`, `examples/first.npy`); import copies them to `bundled/<path>` and to the same `examples/…` path of the workspace. A config file may also give an absolute example path inside the specs directory (MVP-D-044). The `sha256` of an example reference and the `sha256` and `size` of a bundled artifact are facts about the file, so a level may leave them out and import fills them in; a stated value that disagrees with the file fails. Files that are declared this way are not warned about when code is copied. (a) would make the same example mean different files depending on which config file named it; (c) adds an option for what the spec's own paths already say. *Revised in MVP-D-051: a relative example path is looked for beside the config that gives it first, then in the model directory.*
  - **Examples before the merge.** (ii): extraction gets the `examples` of the other levels, merged on their own, because facts read from an example (names, dtypes, ranks of outputs the code doesn't annotate, vision D-020) can't wait for a merge that needs the extraction. If that partial merge fails, extraction runs without examples and the real merge reports the error.
  - **Facts and suggestions from examples.** A tensor shown by an example gives `dtype` and `shape` (the example's sizes, fixed) when the code doesn't describe the field (a `dict` return, a missing annotation, `extract_io: false`); a signature and an example that disagree on dtype or shape fail, naming both, even when a level overrides the field. A dimension the code leaves open (`Shape["* n, 4"]`) is a gap on `shape`, with `{name: dim<i>, min: <size>, max: <size>}` for each dimension of the example as the suggestion. A python value shown by an example is a gap with its schema as the suggestion, never a fact (vision D-020); a table or other file the importer can't read without a table library is a gap with the reason.
  - **Gaps and reasons.** The importer's `notes` give the reason for a path; a note is reported when no level filled its path. Importer config fields are gaps the same way (`importer.entry` when no or several classes have a `predict`, `importer.return_form` when the return annotation isn't read). The suggested config shows the importer's config under `importer:` like any other level.
  - **Run names.** One past the highest suffix of the second, so a pruned name is never reused and a new run never sorts before an older one.
  - **Messages.** Defaults go through the logger (`INFO: default: …`), `env:` lines and `artifact <name> changed since <run>` warnings to stderr, and the result (`imported <name> into <workspace>`, the suggested config and its number of suggestions) to stdout. A failed import's errors and the path of its suggested config go to stderr, exit 2.
  - **`# config:` lines** name each non-suggested `--config` file relative to the workspace. A file is a suggested config when its first line starts `# Suggested config written by`; its live values are re-emitted as live, so passing a suggested config back reproduces its run.
  - **`spec validate`** takes a `spec.yaml` or its workspace directory and runs `servemi_spec.check_workspace`, the check `servemi package` will run.
- **Revisit:** if example files are more naturally kept apart from the model's code (feature 9 meets MLflow models with their own example inputs).

### Generated code

#### MVP-D-015 Tensors and tables have ServeMI's own wire adapters
- **Implements:** R-INT-023, R-INT-024, R-FUNC-SPEC-014, R-FUNC-SPEC-015, R-FUNC-SPEC-017
- **Context:** numpydantic's JSON form of an array is nested lists and Pandera's is its own, while the wire format is `{dtype, shape, data}` and lists of rows (vision D-015, D-047); REST's OpenAPI must equal ServeMI's exported schema.
- **Options:** (a) adopt numpydantic's and Pandera's JSON forms; (b) generated fields keep numpy and Pandera types in memory, wrapped with ServeMI's validators, serialisers and `WithJsonSchema` (the runtime file `_wire.py`); (c) ServeMI's own array and table types, without numpydantic and Pandera.
- **Outcome:** (b). The model receives `numpy.ndarray` (checked by `WireTensor`; MVP-D-049) and `pandas.DataFrame` validated by Pandera; `wire.py`, `wire_tensor.py` and `wire_table.py` of the runtime convert from and to the wire form, checks resizable bounds and batch sizes, and supplies the JSON Schema of its field. The runtime doesn't use `servemi_spec`'s export (a package's own IO classes must not need the spec library's models), so each adapter builds that schema itself, and a feature 6 test (`test_schema_equality.py`) compares every adapter's schema with `servemi_spec.export_json_schema` for tensors and tables, single and batch (MVP-D-032); FastAPI's OpenAPI is then equal to the export (R-INT-024). The codegen POC (`poc/codegen/`) confirmed the tensor half: a numpydantic `NDArray[Shape["4"], np.float32]` wrapped with a `BeforeValidator` (wire form to array) and a `PlainSerializer` (array to wire form) validates, serialises and fails with the field path (`inputs.features`). Tables depend on Pandera with no fallback (MVP-A2): ServeMI's own row model (vision D-015 (b)) isn't kept ready, and if Pandera fails in feature 2 the table kind is decided again.
- **Revised in MVP-D-057:** the tensor wire form is now numpydantic's round-trip form (this decision's (a), for tensors only, implemented by ServeMI's own codec rather than by numpydantic), and the adapters are split: `tensor.py` and `table.py` check in-memory values, `codec_json.py` alone reads and writes the JSON forms. `wire_tensor.py` and `wire_table.py` are gone.
- **Revisit:** if Pandera's pydantic integration or JSON Schema output doesn't hold up in feature 2.

#### MVP-D-016 Serve frames: a text header line and a body
- **Implements:** R-FUNC-INF-002, R-FUNC-INF-006
- **Context:** Vision V-007 asks for length-prefixed frames carrying the codec's media type.
- **Options:** (a) a 4-byte length and a binary header; (b) one ASCII line `<type> <media-type> <length>` then the body; (c) newline-delimited JSON.
- **Outcome:** (b): readable in a hex dump and in tests, binary-safe for later codecs, and the body is never scanned for delimiters. (c) can't carry binary codecs.

#### MVP-D-017 User imports are rewritten to absolute `<mod>._model` imports
- **Implements:** R-FUNC-PKG-013
- **Context:** Copied user code imports its own modules by top-level name (`from knn.util import f`), which doesn't exist in the installed package.
- **Options:** (a) put `_model/` on `sys.path` at import; (b) a meta-path finder that aliases the user's top-level names; (c) rewrite to relative imports; (d) rewrite to absolute imports under `<mod>._model`, on the same line, from `ast` positions; (e) libcst.
- **Outcome:** (d). (a) and (b) leak the user's module names into every process that imports the package, where they can shadow real packages; (c) can't express `import knn.util`, which binds `knn`; (e) adds a dependency to do what `ast` positions do. A pickle that names a user class by its original module (`knn.features.Scaler`) is handled by MVP-D-038 (MVP-OPEN-004).

#### MVP-D-018 Files written into a package keep their SPDX header; rendered files carry none
- **Implements:** R-COMP-001, R-COMP-002
- **Context:** The files written into packages are MIT-0 at source (vision D-008): the templates, the REST app and the MLflow steps module (*the runtime modules were too until MVP-D-050; they are now a library, MIT, with no header*). A package's licence files carry only `metadata.license` (R-COMP-002).
- **Options:** (a) keep the header in copied runtime files and in rendered output; (b) strip it when copying; (c) keep it in runtime files, and write template headers as Jinja comments so rendered files have none.
- **Outcome:** (c). Copied files stay byte-identical to the tested source and say what they are; MIT-0 needs no notice, so it doesn't conflict with the package's licence. Rendered files and the steps module are spec-specific output and carry no header (*revised in MVP-D-035: the MLflow steps module is ServeMI's own code and is MIT-0*).

### Packaging

#### MVP-D-019 Locks: `uv pip compile` for one target, inputs hash in `[tool.servemi]`
- **Implements:** R-FUNC-PKG-005, R-FUNC-PKG-015
- **Context:** Vision D-035 wants one `pylock.toml` per target environment, keyed by its resolution inputs, and MVP-A1 relies on uv.
- **Options:** for resolving: `uv lock` on a generated project, then `uv export` (resolves for every platform); `uv pip compile` for one Python and platform. For the hash: a comment header; `[tool.servemi]` (PEP 751's tool table). For the platform: `x86_64-manylinux_2_39` (noble's glibc); `x86_64-manylinux_2_28`. For installing: from `pylock.toml` only; from `pylock.toml`, with a hashed `requirements.txt` exported from the same lock ready as a fallback; always from the exported `requirements.txt`.
- **Outcome:** `uv pip compile` for the target, `[tool.servemi] inputs`, and `manylinux_2_28`, so the locked versions also install on older glibcs through the `[pinned]` extra. A comment header would be lost by any tool that rewrites the file. The uv version is not an input: a newer uv doesn't make a lock stale. Every install step (`servemi package test`, the deb's postinst) installs from `pylock.toml` only, with no `requirements.txt` fallback: one lock format, used as written, and the strict path shows early whether uv's pylock support holds (MVP-A1).
- **Revisit:** if installing from `pylock.toml` with uv fails; the install format is then decided again. (It worked: features 5 to 12 install from the lock.) *Revised in MVP-D-053: a fifth input, `local_wheels`, while ServeMI's own distributions are built from a checkout. Revised in MVP-D-066: the accelerator index is no longer an `--extra-index-url`; only the index table's packages come from it.*

#### MVP-D-020 The deb bootstraps a pinned uv and a private Python
- **Implements:** R-FUNC-PKG-007
- **Context:** The deb's postinst installs with uv (vision D-038), but noble's archive has no uv, and the target Python may not be noble's 3.12.
- **Options:** (a) download a pinned uv release in postinst and verify its sha256; (b) ship the uv binary in every deb; (c) a separate `servemi-uv` deb that model debs depend on; (d) noble's `python3-venv` and pip.
- **Outcome:** (a): the uv version and checksum are fixed at generation (deterministic source), uv and the package's own interpreter (into which the package is installed directly, so PEP 668's marker applies) live under `/opt/<pkg>/`, and removal deletes them. Postinst needs the network anyway, and that is accepted for the MVP: offline installs are not a goal. (b) adds about 20 MB per deb; (c) needs the apt repository configured before `apt install ./x.deb` works; (d) pins every package to Python 3.12 and gives up hash-checked lock installs.
- **Revisit:** if a uv deb appears in a supported Ubuntu release, or when the apt repository arrives in P3 (then (c)).

#### MVP-D-021 Debs are tested in a container, with the run's wheel as the source
- **Implements:** R-FUNC-PKG-007, R-FUNC-PKG-016
- **Context:** A deb installs the model wheel from its package source, but the wheel is published only after it passes its own test, so the deb's test can't rely on the source.
- **Options:** (a) publish the wheel first, then test the deb; (b) postinst honours `SERVEMI_DEB_WHEELS=<dir>` (a single underscore, outside every config prefix) to install the wheel from a directory instead; (c) embed the wheel for tests only.
- **Outcome:** (b), set only by `servemi package test`, which runs the deb in a clean `ubuntu:24.04` container. (a) orders publishing around testing; (c) would test a different deb from the one published.

#### MVP-D-022 The REST package ships its app in its deb and leaves the service disabled
- **Implements:** R-FUNC-PKG-009, R-SEC-003
- **Context:** The REST server runs in its own environment (vision D-042), needs the generated IO models but none of the model's dependencies, and has no authentication.
- **Options:** for the app code: a third wheel on the package source; files in the REST deb. For the service: enabled at install; installed but disabled; no unit.
- **Outcome:** files in the deb (`/opt/<rest>/app/`, with its own copy of `_schema.py`) and a systemd unit installed but not enabled; the README gives `systemctl enable --now <rest>`. A third wheel would add a publishing step for code that isn't model code; enabling an unauthenticated server on install surprises users, even on loopback.

### Documentation and tests

#### MVP-D-023 Reference models
- **Implements:** R-MAINT-001, R-FUNC-IMP-019, R-FUNC-IMP-020
- **Context:** The SRS tests need small models that cover every source, IO kind and signature shape, kept in the repository (MVP-A4).
- **Options:** (a) a few real public models; (b) synthetic models written for the tests, plus real models only for the success test (SRS §2.4).
- **Outcome:** (b), in `tests/reference/`:

| Name | Source | Covers |
|------|--------|--------|
| `ref-echo` | pure Python | python kind (`str`, `bytes`, `datetime`, a `$defs` record, `dict[str, float]`), parameters, the trivial model of R-PERF-001 |
| `ref-knn` | pure Python | tensor input with a resizable dimension, inference args with `device`, a fetched and a bundled artifact, an `inputs` class, a pydantic return |
| `ref-table` | pure Python | Pandera table in and out, `io.batched: true`, a `dict` return with names from the example |
| `ref-mlflow-tensor` | MLflow pyfunc | named TensorSpec inputs, `params`, a bare tensor output |
| `ref-mlflow-sklearn` | MLflow sklearn | named ColSpec input (table), unnamed single-column output (python list), each output form |

The MLflow models are produced by `tests/reference/mlflow/make.py` with a pinned MLflow and committed (under 5 MB). Fetched artifacts are served by a test HTTPS server with a test CA (`SSL_CERT_FILE`), so `https://` sources are exercised without the internet.

#### MVP-D-024 User documentation in `docs/guide/`, built with MkDocs
- **Implements:** R-MAINT-002, R-MAINT-003, R-FUNC-CFG-001, R-INT-005, R-SEC-002
- **Context:** `docs/` holds the SRS and SDD, whose code blocks are illustrative and must not run under Sybil (R-MAINT-003).
- **Options:** (a) user docs beside the SRS and SDD, with Sybil excluding them; (b) `docs/guide/`; (c) a separate top-level `site/`.
- **Outcome:** (b), with MkDocs (Material theme) and Sybil over `docs/guide/**/*.md`. Pages: getting started, the spec reference, the wire format, the generated CLI and API, config (generated from the config modules at build time, ServeMI's and the importers' alike, R-FUNC-CFG-001), commands, flags (R-INT-005), security (R-SEC-002).

#### MVP-D-027 The latency test runs as written, without tuning for CI
- **Implements:** R-PERF-001
- **Context:** R-PERF-001's 50 ms is measured on GitHub's shared runners, whose timing varies, and performance isn't a focus of the MVP.
- **Options:** (a) settle a CI-specific margin or a dedicated runner now; (b) run the test as written and look at the margin only if it fails; (c) report the latency without failing the build.
- **Outcome:** (b). 50 ms is generous for a trivial model with the JSON codec, so no tuning is planned; (c) would leave a vision requirement unchecked.
- **Revisit:** if the test fails or flakes on CI runners.

### Configuration

#### MVP-D-025 ServeMI's level loader is the one source of every document and config class
- **Implements:** R-FUNC-IMP-010, R-FUNC-CFG-002, R-FUNC-CFG-006, R-FUNC-IMP-007
- **Context:** Vision D-030 builds documents and config with pydantic-settings, keeping ServeMI's own YAML source only for `!replace` and duplicate keys. Its rules also need list indexes in env vars and flags, errors for overlapping paths within one level, and the origin of every value for the suggested config, which pydantic-settings' own env and CLI sources don't provide.
- **Options:** (a) pydantic-settings' sources, with ServeMI's YAML source beside them, and the missing rules dropped or approximated; (b) pydantic-settings' sources, post-processed to recover indexes and origins; (c) ServeMI's level loader (`yamlconf.py`) reads every level (files, env, field-path flags) and merges them, and is the only source that `settings_customise_sources` returns.
- **Outcome:** (c). ServeMI's config, the REST server's config, the spec and package-config builders, and the builder behind each package's `from_env` are pydantic-settings `BaseSettings` classes (the package's `Config` is one too, with `validate_assignment` and a public `from_env`, as vision R-INT-022 and D-048 say: a pydantic model whose only source is the loader, MVP-D-032; *revised in MVP-D-056, formerly `<Wrapper>Config`*), with command options through `CliApp` (ServeMI's own commands; *revised in MVP-D-055: a generated package's command line is `argparse`*), so validation, defaults and the `from_env` code path are pydantic-settings' own. The loader implements `deep_update`'s semantics, except that setting a key, or an empty mapping, below a lower level's value that isn't a mapping fails (MVP-V-006), plus `!replace`, indexes, overlap errors and origins in one place. Vision D-030 records the revision.

#### MVP-D-029 Configuration details settled while building the level loader
- **Implements:** R-FUNC-CFG-002, R-FUNC-CFG-003, R-FUNC-CFG-005, R-FUNC-CFG-008, R-FUNC-IMP-010, R-FUNC-IMP-011, R-INT-005
- **Context:** MVP-V-006 and MVP-D-025 fix the levels and the merge rule. Building them left open where the package-config and importer-config schemas live, what a `--config` file may hold, which command checks which environment variables, where the scope table lives, and a few corners of the merge.
- **Options:** for the **schemas**: (a) each packager and importer distribution defines its own; (b) all of them in `servemi`, with each packager naming its class as `config_model` and each importer its `config_model`. For **`--config` files**: (i) they hold the document only, and ServeMI's config come from `config.yaml`, the environment and flags; (ii) each top-level key goes to the document that has it. For **unknown variables**: (A) check only what the running command builds; (B) check every `SERVEMI__…` name at every start-up. For the **scope table**: a second runtime file; inside `yamlconf.py`.
- **Outcome:** (b), (ii), (B), inside `yamlconf.py`. In detail:
  - **Schemas.** `servemi.package_config` holds `PythonConfig`, `DebConfig(PythonConfig)` and `RestConfig(DebConfig)`; `servemi.importer_config` holds the pure-Python importer's `entry`, `extract_io`, `return_form` and `venv` and the MLflow importer's `output_form`. So ServeMI checks any package-config or importer path (a flag, a variable, a file) without that packager or importer installed. (a) would make `SERVEMI__PACKAGE__DEB__RELEASE` unknown whenever `servemi-package-deb` isn't installed. Like the spec's (MVP-D-028), the package config's `integrity` block is optional in the model and required by the commands that read a written config.
  - **`--config` files.** R-FUNC-CFG-002 lists `--config` among the config levels, so (ii): spec fields and `importer:` go to the spec and the importer, ServeMI's config to the config, and any other key fails, naming the scope it belongs to. `servemi package`'s `--package-config` files are split the same way, between the package config and ServeMI's config.
  - **Unknown variables.** Every command checks `SERVEMI__<SETTING>`, `SERVEMI__SPEC__…`, `SERVEMI__PACKAGE__…` (against the three package configs at once) and `SERVEMI__IMPORTER__…` (against both importers' config at once) at start-up, as R-FUNC-CFG-008 asks; the importer that runs also rejects a setting that is only the other importer's. `env.reject_unknown` is resolved from the levels first, so a file may set it, and applies to variables only: an unknown key in a file or an unknown flag always fails.
  - **Scopes.** The table of scopes, their top-level keys and the leaf names that can only belong to one scope (`device`, `install_root`…) is the last part of `yamlconf.py`, so the generated packages, which read it through the runtime, give the same explanation (MVP-D-002). A field flag of a scope the command doesn't build is refused with that explanation, not passed on as an unknown option.
  - **Merge corners.** A mapping given on a variable or a flag means its leaf assignments, as in a file (`--io.inputs.image.shape[1] "{max: 64}"` changes `max` only), and `!replace` on a variable or flag fails: in the MVP it exists only in files (vision R-FUNC-IMP-010). An empty mapping in a level only makes sure the mapping exists (so `artifacts: {}` survives the merge). A higher level may set a scalar over a lower level's mapping, but a key, or an empty mapping, below a lower level's value that isn't a mapping (a scalar or a list) fails, which is stricter than `deep_update` (MVP-V-006, vision D-030). The text of a variable or flag is taken as it is for a string field, and for an optional string field `null` is null.
  - **Target Python.** A minor version is admitted when the spec's range admits any of its patch releases 0 to 99 or 999 (MVP-D-028's rule), and it must be a supported CPython. A range with a patch floor (`>=3.12.4`) still admits `3.12`; feature 5 resolves the lock for the lowest patch release the range admits.
  - **Flags of config and importers.** An importer's config fields are field flags, `--importer.<setting>` (`--importer.entry knn.model:Knn`, `--importer.extract-io false`), not command options: they differ per importer, which is a data-keyed path in MVP-D-013's sense. Per-importer config lives on `servemi import <source>` (vision R-FUNC-IMP-001): it takes only that importer's config from every level (flags, files, variables), rejects another importer's naming the importer it belongs to, and lists its importer's config in `servemi import <source> --help`, after ServeMI's; `servemi import --help` with no source lists each importer's, labelled. ServeMI's own config fields are field flags too (`--log.level debug`), but unlike the documents' they are listed at the end of the `--help` of each command that reads them (MVP-D-063), apart from the advanced `env.reject_unknown` (R-FUNC-CFG-008); the options were to hide them with the documents' flags or to show them, and R-INT-005 hides only spec and package-config flags. A config flag never shows in the suggested config, which carries the spec and the importer's config only.
  - **Package-config values.** `package.name` is a spec-style name of at most 81 characters (`<metadata.name>-<environment.name>`), `rest.name` at most 86 (its default adds `-rest`), and the prefix `servemi-model-` makes the longest distribution name 95 and 100 characters; `package.env_prefix` may not be `SERVEMI` (ServeMI's own; a model named `servemi` needs another); `deb.maintainer` is `Name <email>`; `deb.install_root` is a normalised absolute path other than `/` (a trailing `/` is dropped); `archive` is a `file://` or `https://` URL; `deb.package_source.index` an `https://` or `file://` URL of a PEP 503 index, `wheels` a `file://` URL of a directory.
  - **What can't be set from a variable or flag.** An optional string field takes empty text, `~` and `null` as null. A data key with capitals, `-`, `.` or `/` (a table column, a group file such as `MLmodel` or `data/x.bin`) can only be set from a file: variable names are lowercased, flags turn `-` into `_`, and `.` and `/` break the path.
  - **Words.** In the code and here, a "scope" is one of the five kinds of configuration the scope table knows: the three configuration scopes of R-FUNC-CFG-003 that are documents, ServeMI's own config and an importer's config; request parameters, the fourth scope of R-FUNC-CFG-003, are never configuration.
  - **Config page.** The generated config reference (`python -m servemi.config`, R-FUNC-CFG-001) lists the importers' config after ServeMI's.
  - **Small rules.** A relative `XDG_*` value is ignored, as the XDG specification says. A malformed variable name (an empty segment, a leading index) or an unreadable value fails even with `env.reject_unknown: false`, which only forgives names that match no field. A trailing `/` on `deb.install_root` is dropped.
  - **Later features.** Feature 5 resolves the lock for the lowest admitted patch; feature 6 gives generated packages the same scope explanations (R-FUNC-CFG-003).
- **Revisit:** at the P3 CLI review (vision D-030).

#### MVP-D-031 Details settled while building the package pipeline and the Python generator
- **Implements:** R-INT-001, R-FUNC-PKG-001, R-FUNC-PKG-003, R-FUNC-PKG-015, R-FUNC-PKG-020, R-FUNC-CFG-004, R-FUNC-CFG-006
- **Context:** MVP-V-007 and MVP-V-008 describe the stages and the generated package; building them left open how a package run reuses the import run's machinery, how generated code is kept `ruff format`-clean without running ruff, and a few corners of the lock and the config stage.
- **Options:** for the **formatting of generated code** (R-FUNC-PKG-002): (a) run `ruff format` over the output; (b) lay out the few data-driven constructs in the generator by ruff's three rules and keep the templates already formatted; (c) accept unformatted generated code. For the **run machinery**: (i) a second implementation for packages; (ii) the import run's workspace functions, parameterised.
- **Outcome:** (b) and (ii).
  - **Formatting.** The templates are written formatted, and the constructs built from data (annotated tensor and table types, `Annotated[np.ndarray, Tensor(...)]` (*`WireTensor` until MVP-D-057*), `Field(...)` calls, example literals) are laid out by `servemi_package_python.fmt`: one line when it fits in 100 columns; else the contents on one indented line; else one item per line with a trailing comma. Literals are double-quoted (`servemi_spec.pykind._lit`), a class docstring is followed by a blank line, and the import block is composed in isort's order, listing only what the generated text uses. (a) would make generation depend on the ruff version and need ruff at run time; (c) fails R-FUNC-PKG-002. The tests run `ruff check` and `ruff format --check` over every rendered file of the corpus specs, with the config in `tests/e2e/ruff-generated.toml`.
  - **Runs.** `create_run`, `set_latest`, `prune_failed` (taking the success predicate: a package run is successful when `dist/` is not empty) and `runs` are the import workspace's functions; a package run is `packages/<spec name>/<packager>/<UTC>/`. `packages/.gitignore` contains `*`.
  - **Lock.** A lock whose `[tool.servemi]` table is missing, or whose hash disagrees with its own `inputs`, is stale ("has no consistent [tool.servemi] table"), so a hand edit can't smuggle a lock in. The uv version is not an input. The earlier runs searched for a reusable lock are those of the same spec name, newest first, across packagers.
  - **Config stage.** `servemi.packaging.config_stage` merges the levels, then validates once against the packager's model with the spec in the validation context. An environment variable for another packager's field is dropped (every command checks all three), while a flag or file key for one fails, saying it is "a field of the deb package config, not of python". The written config holds only what a level set (`exclude_unset`), then the integrity block; the suggested config is always written, even when validation fails.
  - **Generator.** Runtime files were copied verbatim from their distributions' `_runtime/` directories (*until MVP-D-050: the runtime is a library the package imports*). The user's imports are rewritten by `ast` positions to `<mod>._model.<module>`, keeping line numbers (MVP-D-017). `source_hash` is over sorted `<path>\0<sha256>\n` lines, leaving out `*-provenance.yaml` and `_servemi/build.json`. The wheel is built with `uv build --wheel` and `SOURCE_DATE_EPOCH=315532800`; the `dist/.gitignore` that uv writes is removed.
  - **Warnings.** `servemi package` warns once per artifact whose source is a development source (R-FUNC-SPEC-009).
  - **Exit codes.** Bad inputs exit 2; a missing or failing `uv`, or a build that produces no wheel, exits 4 (the environment).
  - **Determinism.** Nothing rendered names the ServeMI version (only `_servemi/build.json` does, which `source_hash` leaves out), and no rendered file carries a licence header (their templates' headers are Jinja comments).
  - **More generator details.** Example files are copied to `_examples/<path without the leading examples/>` and `examples.json` is rewritten to match. A local or development source becomes an absolute `file://` URL in the manifest. `servemi-cli` depends on `uv` and falls back to `python -m uv` when `uv` is not on `PATH`. `servemi-package-python` depends on `servemi-spec` as well as `servemi-cli` (*MVP-D-050: `build.json` no longer lists copied runtime files, and `servemi-codecs` is gone*). The `Packager` protocol also has a `distribution` class attribute, and `LockRequest` and `Sidecars` are the interface types of MVP-V-004's `lock_requests` and `generate`.
  - **Left to later features** (settled in MVP-D-032). The `[pinned]` extra's `python_full_version` markers (R-FUNC-PKG-005); the runtime files `__init__.py` and `_config.py` import (`_wrapper`, `_config`, `_wire_*`), so the generated source is importable only from feature 6; `Params` stays optional in the request until feature 6 settles the required-parameter case (R-FUNC-SPEC-006); the SPDX header of `servemi_codecs/_runtime/__init__.py` and the `check_spdx.py` script (both done in feature 6, MVP-D-032).
- **Revisit:** if the three formatting rules stop matching ruff's output for a construct a later feature generates; then (a) is reconsidered.

#### MVP-D-032 Details settled while building the generated runtime
- **Implements:** R-INT-010, R-INT-011, R-INT-020–023, R-FUNC-CFG-002, R-FUNC-CFG-003, R-FUNC-CFG-008, R-FUNC-INF-007, R-FUNC-INF-008, R-FUNC-INF-014, R-FUNC-SPEC-007, R-FUNC-SPEC-014, R-FUNC-SPEC-015, R-COMP-001
- **Context:** MVP-V-008 to MVP-V-010 describe the runtime (a library since MVP-D-050); building them left open how stdout stays clean while the model prints, how the config levels reach the wrapper, and what was left out of the feature.
- **Options:** for **stdout** (R-INT-020): (a) trust the model not to print; (b) point `sys.stdout` at stderr and keep the real stdout in a private stream. For the **runtime's size**: (i) finish every requirement of the feature, including the docstrings and the model card; (ii) ship the runtime and its tests, and move the generated documentation to the release feature.
- **Outcome:** (b) and (ii).
  - **Stdout.** `predict`, `test` and `serve --stdio` duplicate fd 1 into a private stream, then point fd 1 and `sys.stdout` at stderr, so output from the model, its C libraries and its children cannot corrupt the document or the frames. The single error document of a failed `predict` is written to the private stream too.
  - **Config.** The runtime's config merge with the same level loader as the ServeMI commands (`yamlconf.py`): defaults, `/etc/<pkg>/config.yaml`, `$XDG_CONFIG_HOME/<pkg>/config.yaml`, `<PREFIX>__…` variables, `--config` files, flags. `Model(**fields)` reads none of them; `from_env` reads the variables (*revised in MVP-D-056, formerly `<Wrapper>(**fields)`*). `inference_args.device` is refused with "set `device`"; only `cpu` is accepted until P3.
  - **Errors.** Failures carry a wire code and an exit code (invalid input 2 and 422, model 3, environment 4 and 503, internal 1) and a list of `{path, message}` items; the CLI prints one `error:` line per item of an environment failure.
  - **Bytes.** `Base64Bytes` (in the runtime's `wire.py`) is `bytes` with a strict standard-base64 validator and the spec's JSON Schema, so the generated models keep the exported schema.
  - **Constants and details.** the package's `PackageInfo` holds the steps module (and the rendered `predict` knows if the model is batched); `Wrapper.metadata()` and `version_text()` are public (*revised in MVP-D-054: `PackageInfo` and `Wrapper` are gone; `Model` imports its steps module itself and its `metadata()` and `version_text()` are one runtime call each*); running a package with no command prints the help and exits 2. The root `pyproject.toml`'s dev group gains numpy, numpydantic, pandas and pandera, which the runtime tests need.
  - **Codec and wire.** The JSON codec encodes with `model_dump(mode="json", by_alias=True)`, a pass that writes `NaN`, `Infinity` and `-Infinity` as those strings, and `json.dumps(..., allow_nan=False)`; the generated models set `ser_json_inf_nan="constants"`, and `loads` refuses a bare `NaN`.
  - **Config class.** `Config` (*revised in MVP-D-056, formerly `<Wrapper>Config`*) is a pydantic-settings class with `validate_assignment` and a public `from_env(**fields)`; the plain constructor reads nothing. Its only config source is the level loader (MVP-D-025), so the class is still a plain model to the caller.
  - **Required parameters.** When `parameters` is left out and a parameter has no default, the request fails as invalid input ("parameters are required: <path>", exit 2).
  - **Steps arguments.** `load` receives the generated `ArtifactPaths` and `InferenceArgs` instances (with `device` filled in), as vision D-017 and R-FUNC-SPEC-010 say; a steps module that wants a class of its own builds it from their attributes.
  - **Flags.** An unknown option of a generated package is a usage error (exit 2), without the scope explanation that unknown environment variables get.
  - **Schemas.** The adapters' JSON Schemas are written to equal the export's; the one difference found, `minItems: 1` on a table's or python value's batch, was added to the export (MVP-D-028's rules, now with that one); an empty batch is refused for every kind.
  - **Examples.** `test` reads `.npy`, `.json`, `.csv`, `.parquet` and `.safetensors` example files, one example at a time, with the libraries the model's environment provides (pandas, pyarrow, `safetensors`); an unreadable file or a missing library fails that example (`FAIL <name>` with the cause) and the others still run. A missing dependency of the model itself exits 4.
  - **Details.** `pandera` is `>=0.27.0` because the runtime imports `pandera.pandas` and earlier versions fail on Python 3.14 (MVP-D-049); a download times out after 60 s; `--input-json -` reads stdin; a source with an unsupported scheme fails the fetch before the ones after it are tried.
  - **Sources and sessions.** An `artifact_sources` prefix that is not a URL is a local directory; `http://` is allowed for loopback hosts only; `s3://`, `gs://` and `hf://` fail "not implemented yet"; `--artifact NAME=DIR` for a group verifies each file. Empty batches are refused, an unknown frame type ends a session with exit 2, `--input-file` can't be combined with `--batch`, and a `<pkg>/tests/__init__.py` makes `pytest --pyargs <mod>.tests` work.
  - **Left out, moved to feature 12:** the generated docstrings (R-INT-026), the `python_full_version` markers of `[pinned]` (R-FUNC-PKG-005), the README's model card (R-ML-001, R-COMP-003) and the pickle question (MVP-OPEN-004). Left to feature 12: the wire-format page `docs/guide/reference/wire-format.md` (R-INT-023) and the CI job that runs `scripts/check_spdx.py` (MVP-V-017). Left to feature 11: `/metadata`, the REST conformance test of the wire format, and the session client's "serve session exited" error (R-REL-001). Left to feature 7: `package test`. The tests check that a generated package imports no `servemi*` module but the runtime and `servemi_spec`; installing the wheel into a clean environment is feature 7's `package test`.
- **Revisit:** if a model needs its own stdout (a process manager that reads it); or when the runtime must run on a platform without `dup2` and `PR_SET_PDEATHSIG` semantics.

#### MVP-D-033 Details settled while building `package test` and `import-and-package`
- **Implements:** R-INT-001, R-FUNC-PKG-016, R-FUNC-PKG-018, R-FUNC-PKG-002
- **Context:** MVP-V-011 describes the test; building it left open who runs the install, how the package's commands are kept free of the user's config, how the three commands chain, and what each outcome is.
- **Options:** for **who installs**: (a) ServeMI, for every packager; (b) the packager's `test` (the protocol's method), with ServeMI doing the checks around it and recording the result. For the **isolation** of the package's commands: (i) the caller's environment; (ii) the environment without the caller's `<PREFIX>__…` variables and `PYTHONPATH`, and with `HOME` and the XDG directories inside the temporary directory. For **chaining**: (x) a second implementation of the three stages; (y) the three commands' own request objects, run in order.
- **Outcome:** (b), (ii) and (y).
  - **Packager test.** `servemi.packaging.testing` checks the run's `package-config.yaml` against its integrity block (exit 2 on a hand edit), finds the packager, calls `packager.test(distributable, run, artifact_cache=<cache_dir>)`, records the outcome and exits 0, 3 or 4. The Python packager's `test` is `servemi_package_python.testing.check_wheel`: `uv venv`, `uv pip install -r pylock.toml`, `uv pip install --no-deps <wheel>`, then `<pkg> fetch` (with `<cache>/artifacts` as the first source) and `<pkg> test` in the package's own environment. The result's `environment` holds the Python, platform and uv versions of the machine that tested.
  - **Isolation.** The package's commands run without the caller's upper-case `…__…` variables and `PYTHONPATH`, and with a `HOME` and XDG directories in the temporary directory, so a user's config never reach the test. The temporary directory (the venv and the artifacts) is removed afterwards.
  - **Chaining.** `import-and-package` builds the import and package requests from the same options and levels (`--config` holds the import's config, `--package-config` the package's and carries the integrity block), runs them and then `package test` on every file the packager built. The requests carry an `outcome` mapping that the stages fill in (the workspace, the run and the files built), so no stage prints for the next to parse.
  - **Statuses.** `failed` is a package whose `test` exits 3 or prints a `FAIL`; `not-tested` is everything that kept the test from running (no environment, a failed `fetch`, another exit code, a file the packager can't test). Only `passed` exits 0 (vision D-036).
- **Revisit:** if the install must run on a machine without network access to the index (then the lock's wheels need a local source).

#### MVP-D-034 Details settled while building `servemi-archive`
- **Implements:** R-FUNC-REPO-005, R-FUNC-REPO-006, R-INST-002
- **Context:** MVP-V-016 gives the layout and the checks; building it left open where the artifact bytes come from, what is written when several files are given, and which package parts the archive depends on.
- **Options:** for the **bytes**: (a) always download from the upstream sources; (b) ServeMI's cache directory first, then upstream. For **several files**: (i) publish each as it passes; (ii) check and download everything first, then write. For the **dependency**: (x) `servemi-archive` depends on `servemi` and reuses its run checks (`locate_run`, `check_run_config`); (y) a copy of those checks.
- **Outcome:** (b), (ii) and (x).
  - **Bytes.** `<cache_dir>/artifacts/sha256/<hash>` (where `package test` and the importer leave files, MVP-D-014) is used when its checksum matches; otherwise each upstream source (`https://`, in order) is tried, and a wrong checksum counts as a failed source. A file that can't be got, or whose checksum never matches, exits 4 and nothing is written; a refusal (no passing result, a changed wheel or package config, a development source, a file outside a run, a file that is neither wheel nor deb) exits 2. A source ending `/artifacts/sha256/<64 hex>` is taken to be a mirror, never an upstream (so a real upstream of that shape would be skipped), which is why a target archive's own `file://` mirror URL is not a development source.
  - **Order.** All distributables are checked (run, package config integrity, passing result with a matching hash, no development sources) and their missing artifacts downloaded into a temporary directory; only then the artifacts, wheels, indexes and `results/<file>.test-result.yaml` are written. A file in the mirror with a wrong checksum is replaced.
  - **Scope.** Wheels, and from feature 10 debs (MVP-D-036); any other file is refused. `Packages` is written without `dpkg-dev`, as MVP-V-016 says.
  - **Fix found by its e2e.** The generated `_servemi_steps.load` unpacked `artifact_paths` and `inference_args` with `**`, but the wrapper passes the typed models (MVP-D-032); it now uses `**vars(...)`.
- **Revisit:** when `servemi` itself must write derived artifacts into the mirror (vision D-049), the layout code (`servemi_archive.layout`) has to move out of the publish checks, since `servemi-archive` depends on `servemi`; and when a second host serves the archive (a signed apt repository, vision OPEN-002).

#### MVP-D-035 Details settled while building the MLflow importer
- **Implements:** R-FUNC-IMP-001, R-FUNC-IMP-002, R-FUNC-IMP-020
- **Context:** MVP-D-011 gives the output forms and names; building the importer left open how a signature maps to the spec, where a run's files come from, what the steps module is, and what the reference tests need.
- **Options:** for the **steps module**: (a) a Jinja template rendered per model; (b) one static module whose `CONFIG` line the importer replaces with a literal. For **runs**: (i) `import mlflow`'s client; (ii) the tracking server's REST API with `urllib`. For **dependencies**: (x) `requirements.txt` as it is; (y) plus the libraries the steps module itself needs.
- **Outcome:** (b), (ii) and (y).
  - **Signature.** The leading `-1` of a tensor is the batch, so `io.batched` is true and the spec's `shape` drops it; any other `-1` is a gap with a suggestion of resizable dimensions to fill in. Tensors are named by the signature, or `data` when unnamed (`predictions` for a bare output). All named input columns become one table input `data`, and all named output columns one table output `predictions` (vision R-FUNC-IMP-020); an unnamed single column is a python input `data`, or the python output `predictions`, of its scalar type. `integer`, `long`, `float`, `double` map to `int32`, `int64`, `float32`, `float64` for tensors and to `int` and `float` for table columns; `boolean` to `bool`; `datetime` to a table column of type `datetime` (an unnamed datetime column is a python `string` without a `format`, so it is unchecked). A column with `required: false` is nullable. Mixed tensor and column specs, several unnamed specs, an unsupported dtype or column type, a parameter type other than boolean, integer, long, float, double or string, and a tensor shape that doesn't start with `-1` are errors that name the field. A missing signature leaves `io.inputs` and `io.outputs` as gaps. `params` become `io.parameters` JSON schemas with their defaults (an array when the parameter has a shape).
  - **Names (MVP-D-005 revised).** A tensor or parameter name that isn't a ServeMI name is made one (lowercased, runs of other characters become `_`: `input-ids` → `input_ids`), logged like any default, and the steps module maps it back to the MLflow name. Two names that become the same, or one that can't be made valid, are errors. MVP-D-005 also says the default is overridable; the MVP has no way to rename a field in a config level, so it isn't: to use another name, rename it in the model. Table columns keep their names.
  - **Sources.** A directory gives `file://` sources (development sources, MVP-D-008), the revision `mlflow-run:<run_id>` when `MLmodel` has a `run_id`. `runs:/<run_id>/<path>`, `models:/<name>/<version>` (whose number is `metadata.version` when no level sets it) and `models:/m-<id>` use the server in `MLFLOW_TRACKING_URI`, in MLflow 2's layout or MLflow 3's (MVP-D-067): a run's files are listed through `/api/2.0/mlflow/artifacts/list` and downloaded from `/get-artifact?run_id=…&path=…`, a logged model's through `/api/2.0/mlflow/logged-models/<id>/artifacts/directories` and `/ajax-api/2.0/mlflow/logged-models/<id>/artifacts/files?artifact_file_path=…` (the download URL is the source URL in the spec, a development source on loopback); they are stored in the cache by sha256 (MVP-D-014) and staged under `<cache>/mlflow/` to be read like a directory. An unreachable server is an environment failure (exit 4); a bad reference exits 2.
  - **Steps module.** `_runtime/steps.py` holds the code for every model, so it is ServeMI's own text shipped in the package: it is MIT-0 with its SPDX header (R-COMP-001, CONTRIBUTING.md), is formatted by hand at line length 100 (excluded from the repository's `ruff format`) so the rendered file passes the checks of MVP-V-009 with its `CONFIG` literal written in `ruff format` style, is covered by `scripts/check_spdx.py` like the other `_runtime` modules, and keeps the header in the rendered file after the "generated by servemi import" comment. This is the exception to MVP-D-018's "the steps module carries no header", which describes the pure-Python importer's, whose text is the user's and the spec's. `load` calls `mlflow.pyfunc.load_model` on the group's directory, `preprocess` builds the argument pyfunc takes (an array, a dict of arrays, a DataFrame or a Series) and `params`, `postprocess` converts the returned value by the rules of MVP-D-011 and logs the unknown output form once per process at warning level (vision D-023). The importer writes it into `code/_servemi_steps.py` with its `CONFIG` line replaced by a literal built from the merged spec (input names, parameter names, each output's kind, dtype and signature name) and the signature's input form, so the file is plain Python for the generated package and has no template language.
  - **Dependencies.** `requirements.txt` with local versions removed (MVP-D-011), and `pandas>=2.2.2` when it isn't listed, as the steps module and pyfunc convert through pandas (part of the extracted list, not a default). `mlflow` itself is the porter's to list: a `requirements.txt` without it gives a package whose `load` fails with "a dependency is missing", and the e2e tests show how to swap `mlflow` for `mlflow-skinny`. A line that isn't a requirement (an option, a URL, a path) is skipped with a warning; a bare name makes `environment.dependencies` a gap with a suggestion (the list with `>=0` after each bare name to replace), as MVP-D-028 says, and no dependency list is extracted until a level gives one. The Python range is a gap with the suggestion `>=3.<minor>` of the model's `python_env.yaml`, never below 3.11 (MVP-D-007).
  - **Tests.** The reference models are `tests/reference/mlflow/ref-mlflow-tensor` and `ref-mlflow-sklearn`, written by `make.py` with MLflow 3.1.4 and committed (about 12 KB). The tracking server is a loopback HTTP server inside the test, not the HTTPS server of MVP-D-023, since a run's artifacts are development sources. The e2e tests replace the models' `mlflow` requirement with `mlflow-skinny` and cap Python at 3.12, as MLflow 3.1.4 fails on a 3.15 pre-release.
- **Revisit:** when a model needs a signature feature left out here (arrays, objects, maps, binary columns), or when the output forms need another source than the returned value. *Revised in MVP-D-067: MLflow 3's logged models, and registered versions whose source is not a `runs:/` URI.*

#### MVP-D-036 Details settled while building the Debian packager
- **Implements:** R-FUNC-PKG-004, R-FUNC-PKG-007, R-FUNC-PKG-016, R-FUNC-PKG-017, R-FUNC-REPO-005, R-COMP-002
- **Context:** MVP-V-014 and MVP-D-020 to MVP-D-022 give the deb's layout, its bootstrap and its test; building it left open which uv it pins, how the deb is built and named, how a container is told where artifacts are, and which artifacts a deb brings to the archive.
- **Options:** for **uv**: (a) a version and checksum constant in the packager; (b) the version of the uv that runs the packager. For the **deb's artifacts at publishing**: (i) none, a deb has no manifest; (ii) those of the wheel built in the same run. For **where a test container finds artifacts**: (x) an environment variable; (y) a `/etc/<pkg>/config.yaml` written before the install, which postinst keeps because it is there.
- **Outcome:** (a), (ii) and (y).
  - **uv.** `servemi_package_deb.tree` holds `UV_VERSION` and `UV_SHA256` (the linux x86_64 archive of that release); `install.env` gets them at generation, so the deb is a function of the spec, the package config and ServeMI's version. Changing the pinned release is a change of ServeMI's version.
  - **Build.** `dpkg-deb --build --root-owner-group -Zxz` with `SOURCE_DATE_EPOCH` at the wheel's fixed time, files `0644` and directories and scripts `0755`: two builds of one tree give the same bytes. The deb's version is the PEP 440 one with a pre-release as `~a1`, `~b1`, `~rc1`, a dev release as `~dev1` and a post release as `+post1`; the file is `<pkg>_<debversion>_amd64.deb`. `Depends` is `ca-certificates, curl`; `Installed-Size` counts the files in the deb, not what postinst adds. The copyright file is in the Debian machine-readable format with the authors, `metadata.source` and `License: <metadata.license>` and nothing else (R-COMP-002).
  - **The run.** The deb packager runs the Python packager's `generate` and `assemble`, so a deb run's `dist/` holds the wheel and the deb, and tests the wheel as the Python packager does. `src/deb/` is the tree.
  - **The test.** The container is `ubuntu:24.04` under docker, or podman when there is no docker; a runtime counts only when `<runtime> info` succeeds. The run's `dist/` is mounted read-only at `/dist` and ServeMI's artifact cache read-only at `/servemi-artifacts`; `/etc/<pkg>/config.yaml` is written with `artifacts_dir` and `artifact_sources` before `SERVEMI_DEB_WHEELS=/dist apt-get install -y /dist/<deb>`, then `<pkg> test` runs. Its exit code and `PASS`/`FAIL` lines give the result as for a wheel; a container that exits otherwise is not tested, with the last stderr line as the reason (a failed image pull included); an hour is the longest it may take.
  - **Publishing.** A deb goes into `apt/` after the same checks as a wheel. It has no manifest of its own, so the artifact checks and the mirroring use the manifest of the one wheel in the same `dist/`; a deb with no such wheel is refused (exit 2). A deb adds nothing to `simple/`.
- **Revisit:** when the deb must not download uv in postinst (a uv deb in noble, or the apt repository of P3, MVP-D-020); when the test must run on a second release or architecture; and when the apt repository is signed (vision OPEN-002), which adds a key and replaces `[trusted=yes]`.

#### MVP-D-037 Details settled while building the REST packager
- **Implements:** R-FUNC-PKG-004, R-FUNC-PKG-009, R-FUNC-PKG-016, R-INT-024, R-OBS-002, R-REL-001, R-SEC-003
- **Context:** MVP-V-015 gives the REST deb and its config; building it left open where `/metadata` gets its content, how the server checks requests, how OpenAPI gets ServeMI's schemas, and how a test container is driven.
- **Options:** for **`/metadata`**: (a) the `ready` frame carries the model's metadata; (b) the REST app runs `<pkg> --version` once; (c) the REST packager bakes it in at generation. For **validation**: (i) the REST app checks requests with the generated models and forwards the bytes; (ii) it forwards everything and maps the session's error. For **OpenAPI**: (x) the routes declare the models as FastAPI body types; (y) the routes take the raw body and the document is given the models' JSON Schemas.
- **Outcome:** (a), (i) and (y).
  - **`/metadata`.** The session's `ready` frame gains `metadata` (the dict of the wrapper's `metadata()`, the same one `--version` prints), so the REST server shows what the installed model says without a second process and cannot differ from it. This amends MVP-V-010's `ready` body.
  - **Validation.** The server holds the same `_schema.py` as the model package and decodes each body with `codec.decode`; an invalid one is answered with 422 and the wire error document (the paths of every failing field) and never reaches the session. A valid body goes to the session as received and its `result` or `error` frame goes back as received; `invalid_input` is 422, `model_error` and `internal_error` 500, `environment_error` 503.
  - **OpenAPI.** Routes take the raw body, so FastAPI would otherwise document an opaque body: the routes' `requestBody` and responses are references to `#/components/schemas/<model>`, and the document's `components.schemas` is filled from pydantic's `models_json_schema` with that reference template. A test checks the entries equal each model's exported schema. An `ErrorDocument` schema describes the 422, 500 and 503 bodies.
  - **One thread for the session.** The model process asks to die with its parent (`PR_SET_PDEATHSIG`, MVP-V-010), and Linux counts the parent as the thread that spawned it. A session started on a short-lived thread was killed with it: the first real request got "serve session exited (code -15)". One worker thread therefore starts, uses and closes every session, which also serialises the calls. The stand-in session of the tests sets the same death signal.
  - **States.** `loading` until `ready`; `ready`; `exited` after a session ends mid-request (that request is 503 "serve session exited (code n)", the next starts a new session); `failed` when the start gave an `error` frame or no frame (`/health` is 503 with the reason, the next request tries again).
  - **Lock and tree.** `lock_requests` returns the model's `pylock.toml` and `pylock.rest.toml`, whose name uv accepts only in the form `pylock.<name>.toml`; its requirements are `servemi-inference-runtime>=0.1.0` (MVP-D-050), `fastapi>=0.115` and `uvicorn>=0.32`. `Depends` is `<pkg> (= <debversion>), ca-certificates, curl`. The REST deb reuses the model deb's interpreter, marker, `prerm`, `postrm` and copyright templates (`_interpreter.j2` and `_marker.j2` were split out of `postinst.j2`), writes `/usr/bin/<rest>` (a launcher that runs `python -m app` with `PYTHONPATH=/opt/<rest>`), keeps `/etc/<rest>/config.yaml` if present and installs `<rest>.service` (`DynamicUser=yes`), never enabled.
  - **The test.** Done as the deb's (MVP-D-036): a noble container with the run's `dist/` mounted, the model's config written first, `host: 0.0.0.0` for the REST server, both debs installed, and the server started as the container's command. The test client polls `/health` (half an hour at most), posts each example of the model's wheel to `/predict` from the host through a published loopback port, compares with the example's tolerance, and checks `/metadata` names the package. The e2e test also checks the install, that the unit is not enabled, that REST and the command line give the same answer, 422 for an invalid request, and purge.
  - **Command line and unit.** `<rest>` takes `--version` and `--config FILE` (a config file, before the environment, as the model package's); `/docs` is served beside `/openapi.json`; the unit has `Restart=on-failure`; the README says `host` should change only on a trusted network. The generated tree is ruff-checked with the model package's (`tests/e2e/ruff-generated.toml`) like the rest of the generated output; OpenAPI equality is with the generated models' exported schemas, which equal ServeMI's by MVP-D-015.
  - **Development dependencies.** `fastapi`, `uvicorn` and `httpx` join the workspace's dev group for the app's tests.
- **Revisit:** when the server must run several requests at once (a pool of sessions), serve TLS or authenticate (vision P3), or stream results.

#### MVP-D-038 Docstrings, `[pinned]` markers, pickles and the generated config page
- **Implements:** R-INT-026, R-FUNC-PKG-005, R-ML-001, R-COMP-003, R-FUNC-CFG-001, R-INT-023, R-MAINT-003
- **Context:** Feature 12 settles what R-INT-026 means for each object, how the `[pinned]` markers are written, what MVP-OPEN-004 does, and how the config reference is generated.
- **Options:** for **docstrings**: (a) static text in the templates; (b) text computed from the spec in one module and placed by the templates. For the **marker**: (i) the lock's exact Python; (ii) the lock's Python up to the next minor. For **pickles**: (x) document the limit; (y) alias the user's top-level module names in `sys.modules` while `load` runs; (z) reject pickles by reading their class references. For the **config page**: (p) written by hand; (q) generated by a script from the config modules, with a check.
- **Outcome:** (b), (ii), (y) and (q).
  - **Docstrings.** `servemi_package_python.docs` computes every body from the spec (wrapped to 92 columns so rendered files pass the generated-code ruff check); the templates only place them through the `docstring` filter. The wrapper, `predict`, `predict_batch` and `from_env` carry the description and the model-card pointer; the first three add the inputs, parameters, outputs, the batching note and a call example (the batch one for `predict_batch`), and `from_env` its config and the two lines that make the wrapper; `Inputs`, `InputsBatch`, `Params`, `Outputs` and `OutputsBatch` carry the description, the model-card pointer, their fields and the batching note (a class has no call example, since a class is not called; vision R-INT-026 is revised to match, vision D-060). A call example (on the wrapper, `predict` and `predict_batch`; `from_env` has the first two lines of one, and the IO classes none, since a class is not called) is a doctest of the first spec example that has no file reference, checked by its output keys, and a skipped template when there is none (and for a batch call of a table model). `predict`, `predict_batch` and `from_env` are written out in `__init__.py` (MVP-D-050), so the docstrings are the ones `help()` shows. *Revised in MVP-D-056: the model-card pointer is on `Model` only; `predict`, `predict_batch`, `from_env` and the IO classes no longer carry it.*
  - **README install commands.** `pip install <pkg>` is the library use; the executable use with the tested versions is `uv tool install '<pkg>[pinned]'` (R-FUNC-PKG-005, R-INST-002), with the accelerator index when `environment.index` is set (and, for the uv command, `--index-strategy unsafe-best-match`, MVP-D-066). The uv command names the target Python with `--python <X.Y>` (MVP-D-068). The tested Python is stated; the other versions are those of the packaged `pylock.toml`.
  - **Markers.** Each `[pinned]` entry is `name==version; python_full_version >= "X.Y.Z" and python_full_version < "X.(Y+1)"`, where X.Y.Z is the Python the lock was resolved for (the lock's `python` input, else the target). The lower bound is what was resolved and tested; the upper bound is the next minor, so later patches of the same minor are accepted (earlier ones are not: the lock was resolved on that patch).
  - **Pickles.** While `steps.load` runs (*and, since MVP-D-054, while the steps module is imported*), the user's top-level module names are bound in `sys.modules` to their copies under `<mod>._model`, then removed again, so a pickle naming `knn.features.Scaler` loads and the user's names never stay in the process (MVP-OPEN-004 resolved). This reverses part of MVP-D-017, which rejected aliasing because the names could shadow real packages: for the duration of `load` a user module named like a not-yet-imported third-party package would shadow it. The risk is accepted because it is brief and limited to the model's own load; names starting with `_` are skipped, and a name already in `sys.modules` is never replaced. Every other module of the model's copy is imported while `load` runs, even one the model never imports, and one that fails to import is skipped (logged at debug level), so the pickle itself reports what it needs.
  - **Config page.** `scripts/gen_docs.py` writes `docs/guide/reference/config.md` from the config modules (ServeMI's, the importers' and a generated package's: field, type, default, environment variable, description). The REST server's three config fields are the exception: their config class is a template rendered per package, so the script lists them itself (`REST_ROWS`), and the rows repeat the template's `Field` descriptions and defaults, which `distributions/servemi-package-rest/tests/test_app.py` checks (the descriptions of host, port and model command, and the defaults of host and port), and `--check` fails when the file differs. The `description` of each `Field` is the text of the reference.
  - **Docs checks.** `docs/guide/conftest.py` runs Sybil: `python` blocks, `console` blocks in a scratch directory with `...` matching anything, `{.yaml .spec}` blocks validated as specs, and `{.json .wire-*}` blocks validated against the schema exported for the page's last spec.
  - **CI checks that need their own machine.** The two-runner comparison and the network-namespace run are `scripts/ci_checks.py` steps of `ci.yml` (MVP-V-017); the namespace needs `sudo`, which the GitHub runners have.
  - **Parameters.** Each entry shows its default when it has one, so a parameter without one is visibly required (R-FUNC-SPEC-006). *Revised in MVP-D-056: the heading is plain `Parameters:`; it used to say that a parameter without a default must be given.*
- **Revisit:** when a model's example is too large to put in a docstring, or when a pickle's class references need rejecting instead of aliasing (a spec change to say which modules are the model's).

#### MVP-D-039 An MLflow model without a signature takes its input form from the config
- **Implements:** R-FUNC-IMP-020, R-FUNC-IMP-004 (vision: gaps are filled by config)
- **Context:** Many MLflow models are logged without a signature (the first real one tried, on a public DagsHub server, was). The importer already tells the user to "state the field in a config file", but the steps module needs the input form (array, data frame, column or dictionary of arrays), which only the signature gave, so a config that stated every field still failed with "state it in the signature".
- **Options:** (a) refuse unsigned models; (b) a new importer setting `input_form`, like `output_form`; (c) derive the form from the inputs the config states.
- **Outcome:** (c). The form follows from the config's `io.inputs`: one tensor is passed as an array, one table as a data frame, one python value as a column, several tensors as a dictionary of arrays; anything else is an error naming `io.inputs`. A setting (b) would state the same thing twice and could contradict the inputs. The signature, when there is one, still decides.
- **Revisit:** when a model needs a form the inputs don't imply (a single tensor passed as a dictionary, say): then (b).

#### MVP-D-040 A scalar tensor needs no special annotation
- **Implements:** R-FUNC-SPEC-014, R-FUNC-IMP-020
- **Context:** The spec allows a tensor with no dimensions (`shape: []`), and an MLflow signature output of shape `[-1]` (one number per item) becomes one. Generating its schema wrote `Shape[""]`, which numpydantic rejected (MVP-D-049 has since dropped numpydantic from generated code), so the package failed on import; and a model returning one number (a numpy float) was refused because only arrays were accepted. The §2.4 test on a public model found it.
- **Options:** (a) refuse zero-dimension tensors in the spec; (b) turn them into python values in the importer; (c) keep them in the spec and fix the generated code.
- **Outcome:** (c). `WireTensor` checks the rank, so a zero-dimension tensor needs no special annotation (MVP-D-049), so the wire contract is unchanged. `WireTensor` accepts a Python or numpy number as a zero-dimension tensor.

#### MVP-D-041 The importer reads numpydantic's literal shape form
- **Implements:** R-FUNC-IMP-019
- **Context:** numpydantic accepts two spellings of a shape: the string, `Shape["3, 4"]`, and types, `Shape[L[3], L[4]]` with `L` for `typing.Literal`, where `int` stands for any size (its README uses the second). The importer read only the first, so a model annotated the second way got "can't be read without running the code", although nothing needs running.
- **Options:** (a) keep the string form only and say so in the error; (b) read both.
- **Outcome:** (b). `Literal[n]` is a fixed size and `int` a free dimension, which is a gap like a free `*` in the string form: its name, min and max come from a config file. Any other element in the form is unreadable and says so. The string form with several dimensions (`Shape["3, 4"]`) reaches the importer as a tuple of strings, split at its commas by griffe, and is joined back before it is read. The dtype is unchanged: only the fixed-width dtypes of the spec are read, so a bare `int` or `float` is a gap too, and the error lists the ones that are accepted.
- **Revised in MVP-D-057:** `WireTensor` is now `Tensor`, which keeps this check.
- **Revisit:** when numpydantic adds spellings of a shape (ellipsis, named dimensions as types).

#### MVP-D-042 A model whose artifacts it can't receive is told the signature
- **Implements:** R-FUNC-SPEC-010, R-FUNC-IMP-019
- **Context:** a class whose `__init__` takes only `inference_args` was accepted when the spec listed no artifacts. When the spec did list some, the failure was one line per artifact ("the code's `artifact_paths` has no field `weights` (expected one of none)"), which says nothing about the missing parameter.
- **Options:** (a) warn on a likely mistake only, by reading `__init__` for relative file paths (a heuristic); (b) fail with one message when the spec lists artifacts and `__init__` doesn't take `artifact_paths`, naming the signature to declare; (c) improve only the existing wording.
- **Outcome:** (b). It needs no guess: the spec says the model has artifacts, and the signature says it can't receive them. It is an error, as before, because such a model can't run. (a) is added to the vision as R-FUNC-IMP-025, for P3.
- **Revisit:** with R-FUNC-IMP-025, when the warning for file paths in `__init__` is built.

#### MVP-D-043 A relative path default suggests the artifact's source
- **Implements:** R-FUNC-SPEC-009, R-FUNC-IMP-019
- **Context:** `artifact_paths` fields give the importer only the artifact's name. Authors usually write the file they keep beside the code as the default (`weights: Path = Path("model.pth")`), but the importer ignored it, so the author gave the source, checksum and size by hand.
- **Options:** (a) use a relative default as the source; (b) read a source from the annotation (`Field(json_schema_extra={"source": …})`); (c) suggest the artifact from the default, never apply it.
- **Outcome:** (c). If the default is a relative `Path("…")` (alone, or as the first argument or `default=` of `Field`) naming a file inside the model directory, a gap for that artifact is written to `suggested-config.yaml` with `# suggested` lines for `source` (a `file://` URL of the absolute path, a development source), `sha256` and `size`. A default is a hint about the author's machine and not a statement of what the package needs, so it is never applied (D-020; defaults make a package more conservative only, R-FUNC-IMP-005); and an absolute path, a path outside the model directory or a missing file suggests nothing. (a) was rejected for that reason. (b) was rejected as a second place to configure what the config file already says.
- **Revisit:** when the archive can take a file at import, the suggested source can name it.

#### MVP-D-044 A complete IO suggests an example, with its files in the failed workspace
- **Implements:** R-FUNC-SPEC-012, R-FUNC-IMP-006, R-FUNC-IMP-014
- **Context:** `examples` is always a gap on first import, and a model whose IO is already complete could be offered a request to start from.
- **Options:** (a) suggest a request with synthetic values inline; (b) write the tensors as `.npy` files beside the suggestion and reference them with `{file, sha256}`, in `/tmp`, in the model directory or in the failed workspace; (c) suggest only what the code supplies.
- **Outcome:** (b), in the failed workspace's `examples/`: those files are import's own output, and a failed workspace is never an artifact of a spec, so a suggestion can't be bundled by accident (a successful import copies only the files its spec names). The request has zero-filled tensors at each dimension's minimum and the smallest value a python input's schema allows (a table, a parameter without a default, or a python input whose schema has a constraint the suggestion can't meet (anything but `type`, `enum`, `const`, `minimum`, `exclusiveMinimum` and `minLength`) makes no suggestion), and no response: it only shows that the model runs. It is written only when the IO has no gaps. To make the suggestion usable as written, a config file's example `file` may be an absolute path inside the specs directory (nowhere else, so a config can't make import read arbitrary files); import copies the file into the new workspace as `examples/<name>` and the spec records that relative path. *Revised in MVP-D-052: a failed workspace's `examples/` also holds the example files a config gave from beside itself or by an absolute path.*
- **Revisit:** when a table's rows or a schema's constraints can be made up (P3); absolute paths elsewhere are not planned.

#### MVP-D-045 A missing `metadata.authors` suggests the shape of the list
- **Implements:** R-FUNC-IMP-006, R-FUNC-IMP-007
- **Context:** `authors` is always a gap on first import, and the missing line shows only `authors:`, not that it is a list of `{name, email}`.
- **Options:** (a) the shape with an empty name; (b) the name and email from `git config`; (c) nothing.
- **Outcome:** (a). `# authors: [{name: '', email: null}]` is written as a suggestion: it shows the list and its keys, and uncommented unchanged it fails validation naming `metadata.authors[0].name`, so no placeholder is published by accident. (b) was rejected because it makes the file depend on the machine's git setup and could put someone else's identity in a spec.
- **Revisit:** if a source gives the real authors (a registry, a model card), that value replaces it.

#### MVP-D-046 The pure-Python importer can read a virtual environment
- **Implements:** R-FUNC-IMP-019, R-FUNC-IMP-006, R-FUNC-IMP-007
- **Context:** `environment.python` and `environment.dependencies` are always gaps for a pure-Python model, and the author already has an environment the model works in.
- **Options:** (a) a setting naming a virtual environment, read from its files; (b) run the environment's Python (`pip freeze`); (c) wait for the import scan and detection (P3).
- **Outcome:** (a), setting **`importer.venv`** (`--importer.venv ./venv`; a path, `~` expanded, relative to where `servemi import` runs). Import never runs anything in it (the vision's rule that import doesn't run user code, R-SEC-002): it reads `pyvenv.cfg` for the interpreter's minor version, and the `*.dist-info` directories for the installed packages. The suggestions are `environment.python` as that minor version's range (when it is 3.11 or later) and `environment.dependencies` as `name==version` for the installed packages that provide a module the code imports (found with `ast`, read from each package's `top_level.txt` or `RECORD`), with local versions (`+cpu`) left off. Packages those need in turn are not listed, since the installer resolves them. Only suggestions: nothing is applied until the suggested config is passed back, and a path that isn't a virtual environment fails naming `importer.venv`. What the venv can't give is said, not skipped silently: a Python below 3.11 (or none) suggests no `environment.python`, and no installed package matching the code's imports suggests no `environment.dependencies` (an empty list would read as an answer); each logs a warning naming the setting. Packages that list their files in `RECORD` only are matched too, and a venv inside the model directory is read but its own files are neither copied nor scanned. (b) was rejected: it runs code. (c) is R-FUNC-IMP-027: its model-directory half is MVP-D-064, the active environment P3.
- **Revisit:** the model directory's `.venv` and `venv` are found without being told since MVP-D-064; the active environment (R-FUNC-IMP-027, P3) and the import scan (R-FUNC-IMP-017), which the module-to-package step shares, are still open.

#### MVP-D-047 Commented lines of the suggested config start in column 0
- **Implements:** R-FUNC-IMP-007
- **Context:** a commented line under a live key had its `#` at that key's indentation (`  # version: 1.0.0`), while the commented sections began in column 0 (`#   code:`). Both uncommented by deleting `# `, but the two forms looked unlike, and an editor's "uncomment" command removes a `#` in the first column the same way for every line.
- **Options:** (a) keep both forms; (b) the `#` always in column 0, then a space, then the line's indentation.
- **Outcome:** (b). Every commented line reads `# ` + its real indentation + the line, so the indentation can be read through the comment and deleting the first two characters gives the exact YAML line. Live lines are unchanged.
- **Revisit:** none expected.

#### MVP-D-048 An undescribed input or output is an explicit `null`, with a warning
- **Implements:** R-FUNC-SPEC-020, R-FUNC-IMP-005
- **Context:** a field with no description had no `description` key in the spec, so nothing showed what was missing, while every other optional entry (`citation`, `index`, `response`) is written as an explicit `null`.
- **Options:** (a) leave the key out; (b) write `description: null` on every input and output; (c) also list the missing descriptions in the suggested config; (d) warn at import.
- **Outcome:** (b) and (d). Import's late defaults write `description: null` on each input and output (tensor, table and python kind) that has none, and the report logs the usual `default:` line (R-FUNC-IMP-005) and a warning, `io.outputs.predictions: no description (set io.outputs.predictions.description)`. The models still accept a spec without the key, so hand-written specs and earlier specs stay valid; parameters, inference args and table columns are not covered. (c), and a short comment on every spec entry, are P3 (R-FUNC-SPEC-021); the suggested config's template entries (R-FUNC-IMP-028, MVP-D-065) show where a description goes.
- **Revisit:** with R-FUNC-SPEC-021.

### Versioning

#### MVP-D-026 The spec version is "0" while ServeMI is 0.x
- **Implements:** R-FUNC-SPEC-003, R-CM-001
- **Context:** The vision sets the spec version to ServeMI's major version, and the MVP releases ServeMI 0.1.0, while the spec schema is still expected to change (vision D-021).
- **Options:** (a) spec version `"0"` during 0.x, with 0.x minors free to change it incompatibly, as SemVer allows; (b) release the MVP as ServeMI 1.0.0; (c) spec version `"1"` through 0.x and 1.x; (d) a spec version of its own, independent of ServeMI's.
- **Outcome:** (a). It keeps the vision's rule and is honest about 0.x. The cost, a re-import of every spec at 1.0, is small because specs are generated output. (b) promises stability too early; (c) leaves `"1"` meaning either nothing stable or a 1.x in all but name; (d) changes R-FUNC-SPEC-003 and R-CM-001 for no gain yet. Vision R-FUNC-SPEC-003 and D-059 record the 0.x rule.
- **Revisit:** at ServeMI 1.0.

#### MVP-D-049 A generated package asks for the libraries it imports, with broad ranges; numpydantic isn't one
- **Implements:** R-FUNC-PKG-002, R-FUNC-PKG-005
- **Context:** the generated package required `numpydantic>=1.6,<2` for every tensor model, so a model whose own environment pins numpydantic 2.0.0 could not be packaged (`uv` found the two pins in conflict). The generated code used numpydantic only as an annotation, `NDArray[Shape[...], dtype]`: `WireTensor` already validates the dtype, rank and bounds and writes the JSON Schema, and it replaces numpydantic's own schema entirely. The other libraries the generated code pins had upper bounds (`pydantic<3`, `pandera<1`, `fastapi<1`) that could clash with a model's environment the same way.
- **Options:** (a) widen the numpydantic range to allow 2.x and test both; (b) drop numpydantic from generated packages and annotate tensors as `np.ndarray`; (c) take the spec's numpydantic pin when it has one; (d) check the generated code's requirements against its imports, or against the spec's pins, in a test or at package time.
- **Outcome:** (b), with open-topped ranges and no check of our own. A tensor attribute is `Annotated[np.ndarray, WireTensor(...)]`, and a tensor model requires only `numpy>=1.26`. Every library the generated code pins (pydantic, pydantic-settings, ruamel.yaml, numpy, pandas, pandera, and the REST package's fastapi and uvicorn) is `>=` its lowest tested version with no upper bound, so it asks little of a model's environment. `uv` reports a clash; and four tests (`tests/runtime/test_lowest_bounds.py`) install a python, a tensor and a table package with `uv`'s `lowest-direct` resolution and run each, so a lower bound that is too low fails. They found two: `pandas>=2.1` resolves to 2.1.0, which has no Python 3.12 wheel, and 2.1.x breaks under numpy 2, so the bound is `pandas>=2.2.2`; and pandera before 0.27.0 fails on Python 3.14 (`KeyError: <class 'pandas.core.series.Series'>` while checking a table), so the bound is `pandera>=0.27.0`. A once-off run of the four tests on Python 3.11, 3.12, 3.13, 3.14 and 3.15 passed with these bounds (`SERVEMI_LOWEST_PYTHON=<version>` picks the interpreter; numpy, pandas and pydantic-core are installed from wheels only, so the lowest version with a wheel for that Python is the one tested). The fuller edge testing (every direct requirement at both ends, R-FUNC-PKG-019) is P2. (d) was built and removed: ranges are the resolver's concern.
  - **Revised in MVP-D-050:** these are now the runtime's requirements (`servemi-inference-runtime` asks for them whatever the IO), the generated package asks for `servemi-inference-runtime>=0.1.0`, and the lowest-bounds tests install the runtime's and the spec library's own requirements at their lowest.
- **Reaffirmed in MVP-D-057:** a review planned to bring numpydantic back for in-memory validation; checking numpydantic 2.0.1 (no dtype casting, no zero-dimension shape) kept ServeMI's own tensor check, now `Tensor`.
- **Revisit:** if a newer major release of one of these libraries breaks the generated code in the field: then an upper bound for that library, with the reason.
- **Revised in MVP-D-057:** `WireTensor` is now `Tensor` (`Annotated[np.ndarray, Tensor(...)]`), and the tensor attribute no longer needs numpydantic's validation: its JSON form is written by the codec.

#### MVP-D-050 A generated package imports one runtime library; the standalone rule is dropped
- **Implements:** R-FUNC-PKG-002, R-FUNC-PKG-005, R-COMP-001
- **Context:** vision D-003 and D-004 made packages standalone: every package carried copies of about 1,400 statements of configuration, wire format, command-line, serve and artifact code, so a fix reached a package only by regenerating it, and only about 6% of that code depends on the spec. The copies were generic over the spec (a module passed as a value, a generic wrapper with a cast subclass), which made the generated wrapper hard to follow. The user asked for the shared code to be a library a package imports, with dependency ranges as wide as possible, and for the spec-dependent code to be rendered (a typed wrapper with its constants, not a generic one).
- **Options:** (a) keep copying and only render the wrapper; (b) one runtime library, with `yamlconf` moved into it; (c) one runtime library that depends on `servemi-spec` for `yamlconf`; (d) a light core with extras for tensors and tables.
- **Outcome:** (c). `servemi-inference-runtime` (import `servemi_inference_runtime`) holds the modules that were copied (MVP-V-008); `servemi-codecs` is removed (its codec is a runtime module, which is where R-REUSE-002, a P3 requirement, will be met). A generated package requires `servemi-inference-runtime>=0.1.0` and nothing else of ServeMI's, and its `__init__.py`, `_schema.py`, `_config.py`, `__main__.py` and example test are rendered from templates; the wrapper's `predict` and `predict_batch` are rendered with the spec's types, for the batched or the per-item form. (b) was rejected because `servemi` and `servemi-spec` would then install numpy, pandas and pandera for the loader alone; (d) because conditional requirements add resolution cases for little gain. The runtime's requirements are `servemi-spec==0.1.0`, `pydantic>=2.9`, `pydantic-settings>=2.6`, `ruamel.yaml>=0.18`, `numpy>=1.26`, `pandas>=2.2.2` and `pandera>=0.27.0`, all without upper bounds (MVP-D-049) except `servemi-spec`, which is pinned to the shared version like every ServeMI distribution's dependency on another (MVP-V-001), so a model's environment takes the spec library of the same release; the same holds for `servemi-spec`, whose `pydantic<3` and `ruamel.yaml<0.19` bounds are removed, since it is installed in the model's environment through the runtime. A package therefore also installs `servemi-spec` (pydantic, ruamel.yaml, rfc8785, packaging). Licensing: the runtime is MIT with no SPDX header; the templates and the files still copied (the REST app, the MLflow steps module) stay MIT-0 (MVP-D-018). `servemi-package-python` generates code but doesn't import the runtime, so it doesn't depend on it; its tests and the REST packager do.
  - **Before the runtime is published.** `servemi-inference-runtime` and `servemi-spec` are on no index yet, so `servemi package` (the lock stage) and `servemi package test` need `UV_FIND_LINKS` to name a directory with their wheels (`uv build --wheel --out-dir <dir> distributions/servemi-spec distributions/servemi-inference-runtime`); the end-to-end tests and the CI checks `determinism` and `offline` (`scripts/ci_checks.py`) build the wheels and set it, and the guide says so. The container tests of the deb and the REST deb mount the `UV_FIND_LINKS` directories at the same paths, because the lock names the wheels by path. The REST packager's own lock resolves the same way. A lock made this way names the wheels by local path, so a deb built before publication installs only where those paths exist (the container tests mount them); a published runtime has no such limit. *Revised in MVP-D-053: without `UV_FIND_LINKS`, the lock stage builds the wheels itself from the checkout ServeMI is installed from, and the container tests also mount the directories of the local wheels a lock names, so neither `servemi package` nor `servemi package test` needs `UV_FIND_LINKS`.*
  - **Compatibility.** The generated code names the first runtime release that has the API it calls (`>=0.1.0`), so later runtime releases keep that API working; a break would need a new major version and a bound in the generated requirement.
- **Revisit:** when the runtime is published (the lock and the deb need no `UV_FIND_LINKS`, and the deb and REST end-to-end runs are repeated); if a model's environment can't take `servemi-spec`'s requirements; schemas and examples as generated literals instead of runtime computation, and `fetch` for models with no artifacts, are not decided.

#### MVP-D-051 A relative example file in a config is read from the config's directory first
- **Implements:** R-FUNC-SPEC-012, R-FUNC-IMP-006
- **Context:** an example's `file` was read only from the model directory. A suggested config (or a spec's own `examples/…` entry) copied out of a workspace and passed back with `--config` holds a path relative to that workspace, which the model directory doesn't have, so the import failed on a file the user could see beside the config. A failed workspace keeps `examples/` only for the files import wrote for its own suggestion (MVP-D-044); a suggested config whose example path came from a config level, as in a re-import, has no file beside it in the model directory either, so the path is only usable if it is resolved from where the config is.
- **Options:** (a) resolve a relative example path against the directory of the config file that gives it, then the model directory (the option MVP-D-030 rejected as (a) "next to the config file"); (b) keep the model directory, and make every example path in a suggestion absolute; (c) refuse a relative example path from a config with a message.
- **Outcome:** (a). The directories searched are those of every `--config` file, the last one first (it has the highest priority), then the model directory; the first that holds the file wins. A file found beside a config is copied into the workspace and recorded as `examples/<name>` (as an absolute path inside the specs directory is, MVP-D-044), so the spec never refers outside the workspace; one found in the model directory is recorded as written. A bundled artifact's `path` is still read only from the model directory. A missing file's error names every directory searched. MVP-D-030's objection (the same example meaning different files depending on which config named it) no longer holds: the lookup order is fixed, and the file is copied into the workspace and recorded as `examples/<name>`, so the spec means one file whatever config it came from; the copy is flat (`examples/<basename>`, as for an absolute path), and two files with one name fail the import. (b) leaves a relative path written by hand unexplained, and (c) makes the copied-out suggestion unusable as written. *Revised in MVP-D-052: the copy is made in a failed run too.*
- **Revisit:** if configs come from other places than files (a config from standard input has no directory); a way to mark which directory a path is relative to.

#### MVP-D-052 A failed run carries the example files its suggested config names (a stopgap)
- **Implements:** R-FUNC-IMP-014, R-FUNC-SPEC-012, R-FUNC-IMP-006
- **Context:** an example file found beside a config, or given by an absolute path, is recorded as `examples/<name>` (MVP-D-044, MVP-D-051), but it was copied into the workspace only when the import succeeded, and a failed run deleted its `examples/`. The failed run's suggested config still named `examples/<name>`, with no file beside it, so passing it back failed on a missing file, and since a config gave the examples they were no longer a gap that a new suggestion would fill. A user who suggests an example, then changes another part of the config and re-imports, loses the example at the first failed run.
- **Options:** (a) a failed run copies the example files that its suggested config names by their workspace path, and only those; (b) the suggested config names those files by an absolute path into the run they came from; (c) a folder per spec name outside the runs (`specs/<name>/examples/`) that every run reads and writes; (d) groups of specs that share one IO schema and its example requests (vision D-061).
- **Outcome:** (a), as a **stopgap**. A failed run deletes `code/`, `bundled/` and `examples/` as before, then copies in the example files a config gave from beside itself or by an absolute path inside the specs directory (the ones the spec records as `examples/<name>`), so each run's suggested config can be passed back with `--config` as written, however many failed runs come between, and pruning older runs doesn't break it. Files read from the model directory are not copied, since the model directory still holds them. A failed workspace still never becomes a spec, so MVP-D-044's reason for keeping suggestions there holds. (b) breaks once that run is pruned (`import.keep_failed_workspaces`). (c) needs rules for when the folder's contents go stale after the IO changes, which is (d)'s design work. (d) is the real fix: examples belong to an IO schema, not to an import run. It is planned for P2 (vision R-FUNC-SPEC-022, R-FUNC-IMP-029).
- **Revisit:** when P2's IO groups are built, which replace this; if example files are large enough that a copy per failed run matters.

#### MVP-D-053 The lock builds ServeMI's own wheels from the checkout (a stopgap)
- **Implements:** R-FUNC-PKG-005, R-FUNC-PKG-002
- **Context:** a generated package requires `servemi-inference-runtime`, which requires `servemi-spec` (MVP-D-050), and neither is on an index yet, so `servemi package` failed at the lock stage unless the user had built their wheels and set `UV_FIND_LINKS` (MVP-D-050, "Before the runtime is published"). Every new user and every fresh shell hit this.
- **Options:** (a) the lock stage builds the two wheels from the source tree ServeMI's distributions were installed from (PEP 610 `direct_url.json`) and passes their directory to `uv pip compile` with `--find-links`; (b) leave the runtime out of the lock and install it beside the locked environment; (c) carry the runtime's files in each package again; (d) publish the distributions.
- **Outcome:** (a), as a **stopgap** until (d). It applies only when a lock request names one of the two distributions, both are installed from a local source tree, and `UV_FIND_LINKS` is unset (an explicit directory wins, as the end-to-end tests and the CI checks set it). The wheels go to `<cache_dir>/local-wheels/<hash>/`, where the hash (the first 16 hex characters of a sha256) covers each tree's `pyproject.toml` and `src/`, so a changed source is rebuilt and an unchanged one reused; the directory is filled whole or not at all. An installation from an index has no source tree and adds nothing, so the stopgap retires itself once the distributions are published. A failed build is an environment failure (exit 4, through `run_uv`, MVP-D-031). The source hash is a lock input, `local_wheels`, recorded in `[tool.servemi.inputs]` (MVP-D-019): without it, an earlier run's lock would be reused after the runtime's source changed and would pin the old wheels; the input is present only while the wheels are used, so a lock against published distributions has the usual four. A lock made this way names the wheels by their path in the cache, with the limit MVP-D-050 states for `UV_FIND_LINKS` (a deb built before publication installs only where that path exists). `servemi package test` of a wheel installs from those paths and needs nothing more; the deb and REST container tests mount the directory of every local wheel the run's locks name (`file://…whl` in each `pylock*.toml` of the run, `pylock.rest.toml` included), at the same path, besides the `UV_FIND_LINKS` directories. (b) splits the environment into a locked and an unlocked part, against R-FUNC-PKG-005; (c) reverses MVP-D-050.
- **Revisit:** at the MVP release, which publishes the distributions to PyPI (R-BUILD-001) and so removes the need for this; if a lock naming a cache path must travel to another machine before then.

#### MVP-D-054 The generated package writes out its steps; the runtime is functions it calls by name
- **Implements:** R-FUNC-PKG-002, R-INT-022, R-FUNC-INF-010, R-INT-026
- **Context:** after MVP-D-050 the rendered code was a thin shell. `predict` called the base class's `_run`, which called the runtime's `run_steps`, before `preprocess`, the model and `postprocess` ran; the constructor was `Wrapper.__init__`, which imported the steps module by a string from a `PackageInfo`. A reader of the package learned only that it "calls `_run`", the shape MVP-D-050 had set out to remove. Templating exists so that the generated code can say what it does; otherwise inheritance would do. The review of the generated package (2026-12-02) made clarity and a lack of abstraction a design principle (vision principle 2).
- **Options:** (a) template the whole pipeline inline, error translation included; (b) template the steps, with the details behind named runtime helpers (a context manager for the model's errors, one function for checking the outputs); (c) (b) and no base class: a plain class whose every method is a short call into the runtime; (d) keep the base class, drop `_run`, document the layering.
- **Outcome:** (c). `Model` is a plain class. Its `__init__` builds the config (`runtime.config_from`), checks the artifacts (`runtime.check_artifacts`, which returns their paths), builds the inference arguments, and inside `with runtime.loading_model(DIRECTORY, __name__):` imports the steps module normally (`from ._model import <steps> as steps`) and calls `steps.load`. `predict` (or `predict_batch` for a batched model) is `with runtime.model_errors():` around `preprocess` → model → `postprocess`, then `runtime.outputs_from(outputs, Outputs)`; batching is a Jinja macro's choice between the per-item loop and the batch of one. `fetch`, `test`, `metadata` and `version_text` are a call or two each (`fetch` builds the config with `runtime.config_from`, then calls `runtime.fetch_artifacts`, so an invalid field is an environment failure). `PackageInfo` and `Wrapper` are gone; the generated code passes `DIRECTORY`, `PACKAGE` and the classes it means. The steps module is imported inside `__init__`, not at the top of the package, so `--version`, `fetch` and the docs work while a model dependency is missing, which stays an environment failure (exit 4). The artifact manifest is renamed `_artifacts.json`, since `_manifest.json` read as a manifest of the examples. (a) copies the error handling into every package for no gain in clarity; (d) still hides the steps.
- **Compatibility before the first release.** This feature breaks the runtime's API (`Wrapper`, `PackageInfo`, `cli.main` and `run_steps` are gone; `run_json`, `serve_stdio` and `run_examples` take other arguments; the manifest is `_artifacts.json`) without a new major version: MVP-D-050's compatibility rule applies from the first published release (MVP-D-053), and nothing is published yet. Package runs made before it can't be published (`servemi-archive` finds no `_artifacts.json`) and are made again.
- **Revisit:** if the runtime functions' signatures need to change: the generated code calls them by name, so they are the runtime's compatible API (MVP-D-050).

#### MVP-D-055 The package's command line is `argparse`, written out in its `cli.py`
- **Implements:** R-INT-021, R-FUNC-INF-010, R-FUNC-SPEC-018, R-INT-020
- **Context:** the package's `__main__.py` was one call, `run(Wrapper, argv)`, into the runtime's `cli.py`: a hand-written help text, a token-by-token parser and the command dispatch. Nothing recorded why it didn't use `argparse`; the likely reason was the dotted config flags, which may sit anywhere on the line and were matched by their first segment. ServeMI's own CLI handles such flags with its own parser beside pydantic-settings' `CliApp` (MVP-D-029), but a model consumer isn't expected to know pydantic-settings (vision SRS §2.4).
- **Options:** (a) `argparse` with every config flag rendered explicitly from the package's config and the spec's inference arguments; (b) `argparse` for the commands, the remaining `--path value` pairs collected generically; (c) pydantic-settings' `CliApp` over the config class; (d) keep the runtime's parser and only move the command steps into the package.
- **Outcome:** (a). The package's `cli.py` lists its config flags in `CONFIG_FLAGS` (with their help), builds the parser with subcommands, and writes out each command's steps, calling the runtime's helpers by name (`cli.configure`, `cli.read_request`, `runtime.serve_stdio`, `runtime.run_examples`, `cli.fail`). The config flags and `--config` are accepted before or after the command (the parser has them on both levels, with no defaults; a config flag given twice fails, and the `--config` files of both levels are all read, the ones before the command first); `CONFIG_FLAGS` is checked against the settable fields of the package's config by a test, so a new setting can't lack its flag; values are YAML flow, as before (MVP-V-006); an indexed flag such as `--artifact-sources[0]` is no longer accepted (`--artifact-sources "[a, b]"` sets the list). A usage error is an `InvalidInput` (exit 2), so a failed `predict` still writes its error document (when parsing fails, `main` looks for `predict` among the words it was given, so a usage error where `predict` is only a value, as in `test --config predict`, also writes an error document: an accepted edge case); that includes a snake_case config flag (`--log_level`), which used to exit 4 as a config error and is now a usage error: the parser refuses any `--` option with an `_` in its name, existing or not, with "unknown flag --log_level: use --log-level". `--env.reject-unknown` is accepted but left out of `--help` (`HIDDEN`, vision R-FUNC-CFG-008). `--help` is argparse's, generated, with every flag of this package. (b) keeps part of the parsing out of sight; (c) needs pydantic-settings knowledge to read and conflicts with the loader's levels and origins; (d) keeps 150 hand-written lines.
- **Revisit:** if a setting needs an indexed flag; then a `--set path=value` escape hatch rather than a generic parser.

#### MVP-D-056 The same names in every package: `Model`, `Config`, `Inputs`…
- **Implements:** R-INT-022, R-INT-026
- **Context:** the package wrapper and its config class were named after the model (`KnnModelV2`, `KnnModelV2Config`) while the IO classes were generic (`Inputs`, `Outputs`), so an import read `from knn_model_v2 import KnnModelV2, Inputs`: half named, half not.
- **Options:** (a) all generic, the module as the namespace; (b) all named (`KnnModelV2Inputs`…); (c) one named class with the others nested on it (`KnnModelV2.Inputs`).
- **Outcome:** (a): `Model`, `Config`, `Inputs`, `InputsBatch`, `Params`, `Outputs`, `OutputsBatch` in every package, and the package name says which model it is (`import servemi_model_knn_model_v2 as knn; knn.Model.from_env()`). Code and documentation for one package carry over to another by changing the import, and the templates and docstrings need no name. The docstrings follow (R-INT-026): the model-card pointer is on `Model` only, and the parameters section is headed "Parameters:". (b) makes long, repetitive names; (c) is uncommon Python, and nested classes lose their outer name in schema titles and errors. Vision D-048 records the revision.
- **Revisit:** if users commonly import two packages' names into one namespace.

#### MVP-D-057 The IO classes check in-memory values; the JSON codec alone knows the wire format; the spec says what is cast
- **Implements:** R-INT-023, R-INT-024, R-FUNC-SPEC-014, R-FUNC-SPEC-015, R-FUNC-SPEC-016, R-FUNC-SPEC-023, R-FUNC-INF-006, R-INT-022
- **Context:** the review of the generated package (2026-12-02) found the wire format inside the Python API: a tensor field accepted `{dtype, shape, data}` as well as an array, `model_dump()` wrote that form, and the field types were named after the wire (`WireTensor`, `WireTable`). Using pydantic's, numpydantic's and Pandera's own JSON directly would make a public interface vary with the library versions in each model's environment (MVP-D-049 lets models choose them). The plan was then to validate tensors with numpydantic, but numpydantic 2.0.1 neither casts dtypes (a float64 array or a list of ints fails for a float32 field) nor has a shape for zero dimensions (`Shape[""]` is invalid, `Shape["*"]` rejects `()`), and its errors name only the field. Working around it needed a chain of steps before validation (validating only batches to avoid zero dimensions, then a cast step), and spec fields to describe them. And pydantic's lax mode accepted values nothing in the spec mentioned (`"1"` for an `int`).
- **Options:** for the in-memory check: (a) numpydantic, validating only batches, with a cast step before it; (b) the same, with `Inputs` building a hidden batch of one; (c) ServeMI's own small tensor check; (d) numpydantic with a casting `BeforeValidator`. For where casting happens: (i) in the check, at the boundary; (ii) outputs cast in the importer-written `postprocess`; (iii) the check only tests that a value can be cast, and the steps module casts. For how the spec states it: (x) one `io.casting` for the whole IO; (y) a `casting` per field; (z) an IO-wide default with per-field overrides. For the JSON forms: invent ServeMI's own, or copy the libraries' current forms as a reference.
- **Outcome:** (c), (i) and (x), and the libraries' forms as a reference.
  - **The spec defines the runtime's behaviour.** Nothing a package accepts beyond the exact declared form is left unstated (vision principle 13). `io.casting` is `safe` (the default import writes) or `exact`, for inputs and outputs alike (MVP-V-002). The IO models are pydantic-strict, so python-kind values are never converted; in JSON a python-kind `float` still reads `"NaN"`, `"Infinity"` and `"-Infinity"` (`NonFiniteText`, from `servemi_spec.pykind`, placed after any `Field` constraints).
  - **In-memory checks.** `Tensor` (the old `WireTensor` without its wire half) checks the dtype by the casting rule, the rank and each dimension's bounds, for single items and batches alike, zero dimensions included; `Table` checks a data frame's columns, then each cell, then the Pandera schema, and a single item is a data frame of one row. Both carry the rule in the generated code (`Tensor("float32", (4,), batch=False, casting="safe")`), written inline on the field with no module-level alias. numpydantic stays out of generated packages (MVP-D-049); the importer still reads numpydantic annotations in user code (MVP-D-010).
  - **The codec.** `codec_json.py` is the only module that knows the JSON forms: a tensor is numpydantic 2.0.1's round-trip form `{"type": "numpy", "dtype", "shape", "value"}` with `value` nested, a table Pandera 0.36.0's `to_format="dict"` records, everything else pydantic's JSON, non-finite floats as text (MVP-V-012). It also writes each form's JSON Schema. The field types hand their JSON values to it through pydantic's JSON mode (`json_or_python_schema`), so `decode` is `model_validate_json` and `encode` the model's JSON dump, and in Python the classes see in-memory values only. Golden tests pin the forms (`test_tensor.py`, the spec library's export tests).
  - **Bools.** Under `safe`, numpy calls bool to int or float a safe cast, but a bool is never a number for ServeMI, as in the spec's JSON Schema: `Tensor` refuses a bool array for a numeric dtype, as `Table` refuses a bool cell in a number column, so the two kinds share one rule.
  - **Outputs from an importer's steps.** `postprocess` converts the form of what the model returns (MVP-D-011), never its dtype: the MLflow steps module's tensor outputs are arrays of the dtype the model gave, and the IO classes apply `io.casting` to them.
  - **Arguments.** `ArtifactPaths` and `InferenceArgs` sit on another base, `_Arguments`, which forbids unknown keys but isn't strict: they are built from the config, which has checked its values already, and a record in the inference arguments arrives as a mapping.
  - **Annotations.** Generated modules don't use `from __future__ import annotations`, except `_schema.py` when the spec has records, which may refer to each other in any order. The runtime's own modules dropped it too.
  - (a) and (b) add hidden or extra steps to make up for the library; (d) is a wrapper again; (ii) and (iii) put one rule in two places and would revise vision D-027's "no casts, renames or conversions" in the steps module; (y) and (z) can come later without breaking a spec if a model needs mixed rules. Inventing a form of our own was rejected as less humble than copying the libraries'.
- **Revisit:** when a library changes its JSON form (we decide whether to follow, as a new wire-format version); if numpydantic gains dtype casting and zero-dimension shapes; if a model needs different casting for different fields.

#### MVP-D-058 "Config" everywhere; "settings" only in pydantic-settings' own names
- **Implements:** R-FUNC-CFG-001, R-FUNC-CFG-003
- **Context:** the vision's glossary calls every configuration scope a config (spec, package config, runtime config, request parameters), but the code and the guide said "settings" for ServeMI's and a package's own configuration, so a reader met two words for one thing (review of 2026-12-02).
- **Options:** (a) "config" everywhere; (b) "settings" everywhere; (c) keep both, "settings" for the process and "config" for the documents.
- **Outcome:** (a). `ServemiSettings` is `ServemiConfig` (module `servemi.config`; the document-loading package that held that name is `servemi.levels`), the runtime's `PackageSettings` is `RuntimeConfig` (a generated package's `class Config(RuntimeConfig)`, in `_config.py`), `importer_settings` is `importer_config` (also the key of `spec-provenance.yaml`; 0.x, no history to keep), and the guide's `settings.md` is `config.md`. Messages and `--help` say "config". Only pydantic-settings' own names (`BaseSettings`, `SettingsConfigDict`, `settings_customise_sources`) keep the word.
- **Rejected:** (b) the vocabulary and the files already say config; (c) two words for one idea.
- **Revisit:** none.

#### MVP-D-059 `servemi-model-` on every name derived from the package name
- **Implements:** R-FUNC-SPEC-011, R-FUNC-REPO-004, R-INT-022
- **Context:** vision D-063. The packagers named everything after `package.name`: the wheel, the module, the command, the deb, `/opt/<pkg>`, `/etc/<pkg>` and `~/.config/<pkg>`.
- **Options:** the vision's (a) to (d), and for the MVP: (i) `package.name` holds the prefixed name; (ii) `package.name` stays the bare name and `servemi_spec.names.distribution_name` adds the prefix wherever a name is derived.
- **Outcome:** (ii), so a package config can't drop the prefix and the run directory (`packages/<name>/<packager>/`) and the spec's name stay as they are. `distribution_name` and `module_name` are in `servemi_spec.names`, shared by ServeMI and the packagers. The Python packager renders the prefixed name into `pyproject.toml`, the module directory, the script, the `PACKAGE` constant (so the runtime's `/etc`, `~/.config` and `$XDG_CACHE_HOME` paths and the ready frame follow) and the README. The deb packager names the deb, `Package:` and the document directory the same, and the default `deb.install_root` is `/opt/<pkg>`; the REST packager prefixes `rest.name` (default `<package.name>-rest`) and the model package it depends on and starts (`/usr/bin/<pkg>`). The environment prefix is unchanged. The longest names are 95 characters (81 + 14) and, for the REST deb, 100. `package.env_prefix` may not be `SERVEMI`, which would make a model named `servemi` read ServeMI's own variables (`SERVEMI__…`); it needs another prefix.
- **Details:** generated docstrings that named the package (`_schema.py`, `_config.py`) no longer do, because the longer names broke the 100-column limit (MVP-V-009).
- **Revisit:** none.

#### MVP-D-060 Commands named after the distributions; the importer and the packager are words after the command
- **Implements:** R-INT-001, R-FUNC-IMP-001, R-FUNC-PKG-018, R-FUNC-PKG-020
- **Context:** vision D-064.
- **Options:** the vision's (a) to (d); for the MVP also whether the pure-Python importer moves into its own distribution (`servemi-import-python`), and whether the word stays an options field (a positional for the importer, `--packager` for the packager) or the dispatcher takes it.
- **Outcome:** (c). The words `python`, `mlflow` (importers) and `python`, `deb`, `rest` (packagers) are taken by `servemi.cli` right after the command name, checked against the fixed tables `IMPORTERS` and `PACKAGERS` (an unknown name fails with the list; a missing one asks for it; `--help` needs neither), and handed to the options model as hidden `source` and `packager` fields, so the options models, the requests and the pipelines are unchanged. `servemi package deb <spec>`, `servemi import python <ref>` and `servemi import-and-package python deb <ref>` follow. Each distribution gets a console script (`servemi-import-mlflow`, `servemi-package-python`, `servemi-package-deb`, `servemi-package-rest`; the distribution `servemi-cli` provides `servemi-import-python`), a module `cli.py` of one call, `servemi.cli.run_tool(<command name>, <command>, <word>)`, which runs the dispatcher with the words filled in. Its `--help` and error lines carry the tool's own name. `servemi --help` lists every command with its words and the tools. The suggested config's header and `package-config-provenance.yaml` name the command as `servemi package <packager>`.
- **Rejected:** moving the pure-Python importer into a distribution of its own: `uv tool install servemi-cli` would no longer give a working importer (R-INST-001), and the importer and `servemi-cli` would depend on each other's release. It can follow if the importer set grows (vision D-064's Revisit).
- **Revisit:** none.

#### MVP-D-061 The package is the namespace: generic names stay, with no per-model keyword signatures
- **Implements:** R-INT-022
- **Context:** the review of the generated package (2026-12-02) asked whether usage code should be written like a generic class, with the same names in every package (MVP-D-056). Raised and not taken up: keyword signatures for `predict` per model, accepting either a model or keywords, and plain values for single inputs and outputs.
- **Options:** (a) keep the generic names and `predict(inputs, parameters)` as MVP-D-056 has them; (b) a per-model keyword signature (`predict(image=…, top_k=3)`); (c) accept either form; (d) plain values when a model has one input or one output.
- **Outcome:** (a), reaffirmed. The module is the namespace, so one example carries over to another model by changing the import, and the call stays the one canonical shape (vision principle 10). (b) to (d) give a model's signature a form that depends on its spec, which the same-names rule is there to avoid.
- **Revisit:** if library users ask for keyword calls: vision D-048's Revisit names (c) as the next step.

#### MVP-D-062 User code is imported as written: no detection of top-level work at load
- **Implements:** R-SEC-002
- **Context:** loading a model ran the training code: `log_model.py` imported `tmp_model_train.py`, whose top level trained the model. The cause was top-level training code, since moved under `if __name__ == "__main__":`. MLflow doesn't prevent it either: `python_model=<instance>` is cloudpickled, classes from importable modules are stored by reference so loading imports the module and runs its top level, and "models from code" runs the file at every load.
- **Options:** (a) an `ast` warning at import for top-level statements that do work in the modules the entry reaches; (b) (a) plus copying only the modules the entry reaches (`importer.include` for dynamic imports); (c) copying only the definitions needed (fragile, rewrites the user's code against D-004); (d) a declarative model description (ONNX, TorchScript and `torch.export` through converters fill that role); (e) no change.
- **Outcome:** (e). User code is imported as written (vision D-004) and ServeMI detects nothing: import never runs it (MVP-D-046), and a package runs it only when it loads the model. (a) and (b) stay candidates for P3's import scan (R-FUNC-IMP-017).
- **Revisit:** when P3's import scan is designed.

#### MVP-D-063 Each command's `--help` lists only the ServeMI config it reads
- **Implements:** R-FUNC-CFG-001, R-FUNC-CFG-008, R-INT-005
- **Context:** the packager never reads `specs_dir` (only `importing/` does), but every command's `--help` listed all of ServeMI's config (MVP-D-029).
- **Options:** (a) keep the full list under a clearer heading (explains, doesn't fix); (b) each config field records the commands that read it, and each `--help` lists those; (c) (b), and also reject a flag the command doesn't read (flags and config would behave differently, and wrappers that pass the same flags everywhere would break); (d) split the config model per command (every environment variable and config file changes, and shared fields need a common section).
- **Outcome:** (b). `json_schema_extra["read_by"]` on each leaf field of `ServemiConfig` names the commands, `servemi.config.READ_BY` collects them and `help_text(command)` lists the fields of that command. `packages_dir` is read by `import` too (it leaves the packages directory out of the code it copies). `servemi package` lists `--log.*`, `--packages-dir`, `--archive-dir`, `--cache-dir` and `--packaging.keep-failed-runs`; `servemi import` its own; `servemi spec validate` only `--log.*`. A field a command doesn't read is still accepted on its command line, just not listed. `~/.config/servemi/config.yaml` and `SERVEMI__*` stay one shared document. A test checks that every field names its commands and that each command's list is the one the table gives; it doesn't trace the code, so a command that starts to read a field has to add itself to the field.
- **Revisit:** none.

#### MVP-D-064 A `.venv` or `venv` in the model's directory is read without being told
- **Implements:** R-FUNC-IMP-027, R-FUNC-IMP-019, R-FUNC-IMP-006
- **Context:** `importer.venv` (MVP-D-046) is a flag to type for every model, and most models keep their environment beside the code.
- **Options:** (a) keep detection in P3; (b) when `importer.venv` isn't set, look for `.venv`, then `venv`, in the model's directory; (c) (b) and the active environment (`$VIRTUAL_ENV`).
- **Outcome:** (b). The first of `<model dir>/.venv` and `<model dir>/venv` that holds a `pyvenv.cfg` is used: import logs "using the virtual environment at …; set importer.venv to choose another" and writes the path into the suggested config as an extracted `importer.venv`, so a re-import reads the same one. Everything else is MVP-D-046: read files only, never run, suggestions only. A named `importer.venv` wins and is never second-guessed. The active environment stays in P3: it would make an import's result depend on the shell it runs from, against the vision's rule that behaviour doesn't depend on the environment.
- **Rejected:** (a) a flag to type for every model.
- **Revisit:** with the active environment, in P3.

#### MVP-D-065 The suggested config shows the whole structure: template entries
- **Implements:** R-FUNC-IMP-028, R-FUNC-IMP-007
- **Context:** the suggested config showed values but not structure: an empty `parameters: {}`, `tags: []` or a `null` citation gave no hint of what fills it, and the long form of a short field (`shape`) wasn't visible at all.
- **Options:** (a) rewrite every value into its long form (noisy for fixed sizes, changes the files people diff, leaves empty collections blank); (b) values stay as they are, and each empty collection or unset field gets one commented template entry with every key; (c) (b) and a JSON Schema header line, so an editor completes and checks the file; (d) a separate `config-reference.yaml` (the structure isn't where one edits).
- **Outcome:** (b) in the MVP, (c) in P3 (R-FUNC-IMP-030). Where a collection is empty or a field or key is unset, one commented line follows, marked `# template`, with every key and `<placeholders>`: `tags: [<tag>]`, `artifacts: {<name>: {source: <url>, sha256: <sha256>, size: <bytes>}}`, `parameters: {<name>: {type: <type>, default: <default>}}` and so on; `inputs` and `outputs` always have one line per kind (`python`, `tensor`, `table`), and a `shape` has its long form `[{name: <name>, min: <min>, max: <max>}]` beside it. MVP-D-047's rule holds: the `#` is in column 0 and each line can be uncommented on its own (replacing the line it stands for). A template left as it is fails the spec's own checks where the field has a format (`<name>` is no kebab name), but a free-text field (`citation`, `tags`) accepts a placeholder as its text. The templates are a table in `servemi.importing.suggested`; the package config's suggested file has none yet.
- **Rejected:** (a) and (d), as in the options.
- **Revisit:** the package config's templates, and the JSON Schema line, in P3.

#### MVP-D-066 The accelerator index serves only the accelerator packages
- **Implements:** R-FUNC-PKG-015, R-FUNC-PKG-005, R-INST-002
- **Context:** The §2.4 success test's PyTorch model could not be locked. The lock added the accelerator index with `--extra-index-url` (MVP-D-019), so uv's default `first-index` strategy took every package the PyTorch CPU index carries from that index alone. That index mirrors common libraries at old versions (`packaging` ≤ 24.1, `numpy` ≤ 2.5.4), so `servemi-spec`'s `packaging>=24.2` could not be met, and a model's own `numpy` pin could not either. The reference models have no torch, so no test reached the index. The README's `uv tool install '<pkg>[pinned]' --extra-index-url <index>` fails the same way (checked: the `[pinned]` set gives "No solution found"); `pip` merges indexes and the deb installs the lock's URLs with `--no-deps`, so neither is affected.
- **Options:** for the **lock**: (a) `--index-strategy unsafe-first-match` (still the first index with a compatible version: numpy came out as the mirror's 2.5.4, and the lock follows what the mirror happens to carry); (b) `--index-strategy unsafe-best-match` (the newest version on either index: correct versions, but any package name on an arbitrary `https://` index can win); (c) resolve a generated `pyproject.toml` in which the index is explicit and only the accelerator index table's packages are pinned to it with `tool.uv.sources`, PyTorch's own recommended uv setup. For the **README's uv command**, which can't pin a package to an index: (x) add `--index-strategy unsafe-best-match`; (y) a series of commands, the accelerator packages first from the index alone, then the package from PyPI (works for a project environment, but `uv tool install` builds its environment in one command, and R-INST-002 asks for one install command); (z) publish the lock beside the wheel and install from it, as the deb does (also a series, and an archive change).
- **Outcome:** (c) and (x). The lock's inputs are unchanged: the pinned packages follow from `dependencies` and `index` (the table is ServeMI's, like the platform). The resolution method is not an input either, so a lock with an index resolved the old way is still reused by its hash; before the release none exists outside development, and deleting it, or passing a fresh `--lock`, resolves again. The steering covers the spec's direct dependencies only; a torch reached only through another library comes from PyPI, which the install check reports (R-FUNC-INF-013). The README's uv command takes the looser strategy because it pins every version with `==`, so best-match can choose another copy of a version but not another version, and the README says why the flag is there. Without the index, both README commands still install the default index's build, a larger download (R-INST-002). `tests/e2e/test_accelerator_index.py` serves a dummy `torch` and an old `packaging` from a local HTTPS index and checks the lock's sources and the README's uv command, with and without the flag; it fails on the old lock with the success test's error.
- **Rejected:** (a), as it lets the mirror choose common libraries; (b), as it trusts any index for every name; (y) and (z) for the MVP, as they change R-INST-002's one command.
- **Revisit:** when a model needs an accelerator package reached only through another dependency, or when uv can pin a package to an index on the command line.

#### MVP-D-067 MLflow references in MLflow 2's and MLflow 3's layouts
- **Implements:** R-FUNC-IMP-020, R-FUNC-IMP-001
- **Context:** The §2.4 success test's MLflow models, logged with MLflow 3.18, could not be imported. In MLflow 3, `log_model` creates a *logged model* (`m-<id>`) with its own artifact root instead of files under the run's `model/`, and a registered version's source is `models:/m-<id>`; in MLflow 2 a registered version's source is the run's artifact URI (`mlflow-artifacts:/…/<run_id>/artifacts/model`), not `runs:/`. The importer (MVP-D-035) looked only for `<path>/MLmodel` among a run's artifacts and accepted only a `runs:/` version source, and its tests used a fake server shaped that way, so only MLflow 2 runs imported. MVP-A3 promises MLflow 2.20 to 3.x.
- **Options:** (a) support MLflow 2 only and tell MLflow 3 users to log with `artifact_path` under MLflow 2; (b) read logged models through `import mlflow`'s client; (c) read both layouts through the tracking server's REST API, as for runs; (d) download a logged model through the artifact proxy (`/api/2.0/mlflow-artifacts/artifacts/<artifact URI path>`), which only a server that proxies artifacts has.
- **Outcome:** (c). `runs:/<run_id>/<path>` is the run's own artifacts when they hold `<path>/MLmodel`, else the logged model named `<path>` among the run's `outputs.model_outputs` (`runs/get`, then `logged-models/<id>`), as MLflow itself resolves it. `models:/<name>/<version>` follows the version's source: `runs:/…` as above, `models:/m-<id>` as a logged model, and otherwise the part after `/<run_id>/artifacts/` as a path in the version's run. `models:/m-<id>` is a logged model directly; aliases (`models:/<name>@<alias>`) are not supported and fail naming the accepted forms. A logged model's files are listed with `/api/2.0/mlflow/logged-models/<id>/artifacts/directories` and downloaded from `/ajax-api/2.0/mlflow/logged-models/<id>/artifacts/files?artifact_file_path=<path>`, the endpoint MLflow's own UI uses, which is the source URL in the spec; its revision is `mlflow-model:<id>`. Checked against a loopback MLflow 3.18 server and DagsHub, which serve these endpoints without credentials for a public repository. `tests/e2e/test_mlflow_server.py` runs a real MLflow 3.18 server with the reference tensor model logged by an MLflow 3 and an MLflow 2.22 client, imports all five reference forms, downloads every recorded URL against its checksum, and packages the MLflow 3 registered version.
- **Rejected:** (a), as MLflow 3 is what a model logged today uses; (b), as the importer never imports `mlflow` (MVP-D-035); (d), as it depends on how the server stores artifacts.
- **Revisit:** when a server lacks the `ajax-api` endpoint, or when aliases are needed.

#### MVP-D-068 The README's uv command names the tested Python
- **Implements:** R-FUNC-PKG-005, R-INST-002
- **Context:** In the §2.4 success test, `uv tool install '<pkg>[pinned]'` from the archive built the tool's environment on the newest Python on the machine (3.15), although the wheel's `Requires-Python` and the archive page's `data-requires-python` said `>=3.12,<3.13`: uv ignores the upper bound of `Requires-Python`, as its documentation says, while pip respects it. Every `[pinned]` entry has a `python_full_version` marker for the target Python (MVP-D-038), so on 3.15 none of them applied and the tool held untested versions, with nothing to say so; MLflow only warned that the Python differed from the one the model was saved with.
- **Options:** (a) `--python <target X.Y>` in the README's uv command; (b) rely on `Requires-Python` (uv ignores its upper bound); (c) drop the markers from `[pinned]` (the pins would then fail to install on other Pythons instead of being skipped, but uv would still choose the newest Python); (d) state the Python in the README's prose only.
- **Outcome:** (a): `uv tool install '<pkg>[pinned]' --python <X.Y>`, the minor version the lock was resolved for, with a sentence saying why. pipx, which the README mentions as the alternative, needs the same Python, so it is mentioned as `pipx install --python`. The `pip install` command is the library use and keeps the spec's range. `tests/e2e/test_archive.py` and `tests/e2e/test_accelerator_index.py` install with the README's `--python`.
- **Rejected:** (b), as the success test showed it doesn't hold; (c), as it still leaves uv choosing the Python and breaks the markers' purpose (MVP-D-038); (d), as a command copied without its prose installs the wrong set silently.
- **Revisit:** if uv starts respecting `Requires-Python` upper bounds, or when packages carry more than one tested Python.

#### MVP-D-069 A table example file holds one row
- **Implements:** R-FUNC-SPEC-012
- **Context:** In the §2.4 success test, a one-row CSV example for a table input failed its example with "expected one row object". An example is one item (MVP-V-002), and a table field's single item is one row object, whether the model is batched or not (MVP-V-012, vision R-FUNC-SPEC-015, D-015), but the runtime read every table file as a list of rows, so no CSV or Parquet example could ever pass, although MVP SRS R-FUNC-SPEC-012 promises them.
- **Options:** (a) the runtime reads a table file as its one row, and a file with another number of rows fails the example; (b) the packager marks table files in `_examples/examples.json` and the runtime reads the marked ones as a row (a mark for what is always true); (c) the wire format accepts a list of one row for an item (a change of the wire format for an example's sake); (d) drop table files from R-FUNC-SPEC-012.
- **Outcome:** (a). The error names the file and its row count. Both the Python package's `test` and the REST package's test read files through `servemi_inference_runtime.testing`, so both follow it. The row count is checked when the example runs (`test`, `servemi package test`), not at import: the spec library doesn't read table files (MVP-D-028's check of examples against the IO schema covers inline values).
- **Rejected:** (b), (c) and (d), as in the options.
- **Revisit:** if table examples ever need several items, i.e. batch examples (MVP-V-002 keeps examples single).

#### MVP-D-070 The first release: `servemi-cli`, a manual first upload, and what CI's first run found
- **Implements:** R-BUILD-001, R-INST-001, R-FUNC-PKG-003, R-REL-003
- **Context:** The MVP was merged before it had a remote, so CI and the release workflow first ran on 2026-12-07. PyPI refused `servemi` as too similar to `serveml` (its check folds `i` and `l`). It also allows one *pending* trusted publisher per repository, workflow and environment, and `release.yml` publishes all eight distributions from one job. CI's first run failed three ways: on Python 3.11 and 3.12 `argparse` read `fetch --artifact` as an ambiguous abbreviation of the main parser's `--artifacts-dir` and `--artifact-sources`; `scripts/ci_checks.py` still called `servemi package <spec> --packager python` (MVP-D-060 changed it) and the package's command by its unprefixed name (MVP-D-059); and the determinism check built ServeMI's wheels in a temporary directory, which the lock names, so each run had its own lock and its own source, while `| tail -1` hid the failure.
- **Options:** for the name, vision D-065. For the first upload: (a) upload 0.1.0 by hand with an account-scoped token, then add the trusted publisher to each existing project and delete the token; (b) one job and one environment per distribution, so each pending publisher differs. For abbreviations: (c) a different flag name; (d) no abbreviations at all.
- **Outcome:** the CLI distribution is `servemi-cli` (vision D-065); its command, import name and config and cache directories stay `servemi`. (a): the publish step skips files PyPI already holds, so tagging `v0.1.0` after the manual upload runs cleanly, and every later release goes through CI. (d): `servemi_inference_runtime.cli.ArgumentParser` sets `allow_abbrev=False`, so a generated package takes only flags spelled in full, on every Python (an abbreviation was never documented). The offline check uses the packager word and the `servemi-model-` command, the CI wheels have a fixed directory (`<tmp>/servemi-ci-wheels`), the digest step runs in `bash` with `pipefail`, and the offline check's steps, which run as root under `sudo unshare`, write no bytecode (it was root-owned and the runner couldn't delete it; found by the second run). `release.yml` builds each distribution by its directory, since the CLI's directory is still `distributions/servemi/`.
- **Rejected:** (b), eight environments for a limit that only binds the first release; (c), which leaves every other prefix ambiguous.

## 5. Appendixes

None. Open questions are listed in the [MVP SRS appendix](mvp_requirements.md#appendix-a-open-questions).
