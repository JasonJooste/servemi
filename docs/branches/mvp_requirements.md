# Software Requirements Specification
## For ServeMI — MVP phase

Version 1.1  
Prepared by Jason Jooste  
Personal open-source project  
2026-12-07

> **Status:** merged into `main` (2026-12-07): every feature is merged and the §2.4 success test has been shown; feature 42 prepared the first release. Done: features 1 (`mvp-poc`), 2 (`mvp-spec`), 3 (`mvp-config`), 4 (`mvp-import`), 5 (`mvp-package`), 6 (`mvp-runtime`), 7 (`mvp-test`), 8 (`mvp-archive`), 9 (`mvp-mlflow`), 10 (`mvp-deb`), 11 (`mvp-rest`), 12 (`mvp-release`), 13 (`mvp-mlflow-config`), 14 (`mvp-scalar-tensor`), 15 (`mvp-shape-literals`), 16 (`mvp-init-signature`), 17 (`mvp-artifact-suggestion`), 18 (`mvp-example-suggestion`), 19 (`mvp-authors-suggestion`), 20 (`mvp-venv`), 21 (`mvp-suggested-alignment`), 22 (`mvp-io-descriptions`), 23 (`mvp-lean-dependencies`), 24 (`mvp-open-ranges`), 25 (`mvp-lowest-pythons`), 26 (`mvp-inference-runtime`), 27 (`mvp-example-paths`), 28 (`mvp-example-carry`), 29 (`mvp-local-runtime`), 30 (`mvp-package-clarity`), 31 (`mvp-codec`), 32 (`mvp-config-names`), 33 (`mvp-package-prefix`), 34 (`mvp-command-names`), 35 (`mvp-help-config`), 36 (`mvp-venv-detect`), 37 (`mvp-suggested-templates`), 38 (`mvp-accel-index`), 39 (`mvp-mlflow3`), 40 (`mvp-install-python`), 41 (`mvp-table-example-row`), 42 (`mvp-pypi`). The plan and each feature's progress are in [§2.6](#26-apportioning-of-requirements). How each requirement is built is in [mvp_design.md](mvp_design.md). Open questions for this phase are marked `❓ MVP-OPEN-nnn` and listed in [Appendix A](#appendix-a-open-questions).

## Table of Contents
<!-- TOC -->
* [1. Introduction](#1-introduction)
    * [1.1 Document Purpose](#11-document-purpose)
    * [1.2 Product Scope](#12-product-scope)
    * [1.3 Definitions, Acronyms, and Abbreviations](#13-definitions-acronyms-and-abbreviations)
    * [1.4 References](#14-references)
    * [1.5 Document Overview](#15-document-overview)
* [2. Product Overview](#2-product-overview)
    * [2.1 Product Perspective](#21-product-perspective)
    * [2.2 Product Functions](#22-product-functions)
    * [2.3 Product Constraints](#23-product-constraints)
    * [2.4 User Characteristics](#24-user-characteristics)
    * [2.5 Assumptions and Dependencies](#25-assumptions-and-dependencies)
    * [2.6 Apportioning of Requirements](#26-apportioning-of-requirements)
* [3. Requirements](#3-requirements)
    * [3.1 External Interfaces](#31-external-interfaces)
    * [3.2 Functional](#32-functional)
    * [3.3 Quality of Service](#33-quality-of-service)
    * [3.4 Compliance](#34-compliance)
    * [3.5 Design and Implementation](#35-design-and-implementation)
    * [3.6 AI/ML](#36-aiml)
* [4. Verification](#4-verification)
* [5. Appendixes](#5-appendixes)
<!-- TOC -->

## Revision History

| Name | Date | Reason For Changes | Version |
|------|------|--------------------|---------|
| Jason Jooste | 2026-11-26 | First draft. | 0.1 |
| Jason Jooste | 2026-12-03 | The phase is complete: features 1 to 41 are merged and the success test is shown; ready to merge into `main`. | 1.0 |
| Jason Jooste | 2026-12-07 | Feature 42: the first release (the CLI distribution is `servemi-cli`, CI's first run fixed; design MVP-D-070). The merge into `main` was on 2026-12-07. | 1.1 |

## 1. Introduction

### 1.1 Document Purpose

This document defines what the MVP phase of ServeMI must deliver. It does not restate the vision: every requirement here is a vision requirement tagged `MVP` in [vision SRS §2.6](../vision_requirements.md#26-apportioning-of-requirements), cited by ID, with what the vision leaves out: which part falls into the MVP, acceptance criteria, exact limits, edge cases and how it is verified. **How** the MVP is built is in [mvp_design.md](mvp_design.md). The document is also the phase's plan: §2.6 lists the feature branches, their order and their progress ([CONTRIBUTING.md](../../CONTRIBUTING.md#phase-documents)).

### 1.2 Product Scope

The MVP is the first usable ServeMI: two importers and three kinds of package (D-053). It shows the central claim of the vision, that one spec yields several working packages, end to end:

- import a pure-Python model and an MLflow model into complete specs, automatically;
- package each as a Python package, a Debian package (Ubuntu noble, amd64) and a REST server;
- test each package in a clean environment and publish it into a local archive with an artifact mirror;
- call each model through the generated CLI, the Python API, a serve session and REST.

**Out of scope for the MVP**, as tagged in the vision: interactive import and suggestions as prompts (R-FUNC-IMP-008), per-level provenance and the other P3 import assistance, the CUDA device class, arm64, apt system dependencies, Docker, ROS, ONNX, conda, bulk tooling and hosted repositories, binary codecs, config migration.

### 1.3 Definitions, Acronyms, and Abbreviations

This document uses the [vision SRS glossary](../vision_requirements.md#13-definitions-acronyms-and-abbreviations), plus:

| Term | Definition |
|------|------------|
| Feature | One feature branch of this phase, `mvp-<feature>`, implementing the requirements §2.6 assigns to it. |
| Reference model | A small model kept in the repository's tests to exercise ServeMI end to end: one per source and IO kind (§2.5, MVP-D-023 in the design). |
| ServeMI test suite | The pytest suites in each distribution's `tests/` and the end-to-end suite in `tests/e2e/` (design MVP-V-001). |

### 1.4 References

| Reference | Relied on by | Location |
|-----------|--------------|----------|
| Vision SRS | Whole document | [`../vision_requirements.md`](../vision_requirements.md) |
| Vision SDD | Whole document | [`../vision_design.md`](../vision_design.md) |
| MVP SDD | §3, §4 | [`mvp_design.md`](mvp_design.md) |
| Contributing guide | §1.1, §2.6 | [`../../CONTRIBUTING.md`](../../CONTRIBUTING.md) |
| RFC 8785: JSON Canonicalization Scheme | R-FUNC-SPEC-019 | <https://www.rfc-editor.org/rfc/rfc8785> |

The vision SRS's references (PEPs, pydantic, uv, MLflow, FastAPI…) apply unchanged.

### 1.5 Document Overview

Section 2 gives the MVP's context, constraints, assumptions and the feature plan. Section 3 holds one table per vision requirement group: each row is a vision requirement tagged `MVP`, with its MVP acceptance criteria, verification method and the feature that implements it. Only the MVP part of a requirement tagged with several phases is in scope. Section 4 maps requirements to test suites. Appendix A lists this phase's open questions. Keywords follow the vision: **shall**, **should**, **may**.

## 2. Product Overview

### 2.1 Product Perspective

The MVP is ServeMI's first release, on PyPI as `servemi-cli` (the `servemi` command, vision D-065) with its first-party distributions (vision V-002). Its end-to-end path:

```
reference model ──servemi import──▶ specs/<name>/<run>/ ──servemi package──▶ packages/<name>/<packager>/<run>/
 (pure Python, MLflow)               spec, code, suggested     python │ deb │ rest      src/, dist/, lock
                                     config                                   │
                                          servemi package test ◀──────────────┘
                                                   │ passing test-result.yaml
                                                   ▼
                                    servemi-archive publish ──▶ local archive (simple/, apt/, artifacts/)
                                                   │
          uv tool install / apt install ./…deb / REST unit ◀── consumer, then <pkg> fetch, predict, serve --stdio
```

### 2.2 Product Functions

- **Import** a pure-Python model or an MLflow model automatically, into a spec workspace with a complete spec, the user code, a steps module, a suggested config and a provenance sidecar.
- **Package** a spec as a Python package, a deb or a REST server in one `servemi package` run, then **test** it in a clean environment.
- **Publish** tested packages and their artifacts into a local archive, served by one opinionated HTTP server.
- **Run** a package: CLI with JSON, Python API, serve sessions, REST.

### 2.3 Product Constraints

The vision's CON-1 to CON-10 apply. The MVP adds:

| ID | Constraint | Kind |
|----|-----------|------|
| MVP-CON-1 | Linux on x86_64 only (R-PORT-001); debs for Ubuntu 24.04 (noble) on amd64 only (R-FUNC-PKG-007). | Mandatory, internal |
| MVP-CON-2 | ServeMI itself supports CPython 3.11 to 3.15, the versions not end-of-life at the MVP release (R-PORT-002); specs and generated packages need 3.11 or later (design MVP-D-007). | Mandatory, internal |
| MVP-CON-3 | The `cpu` device class only (R-INT-010, R-INT-011) and the JSON codec only (R-FUNC-INF-006). | Mandatory, internal |
| MVP-CON-4 | Automatic import only: `--interactive` exists and, with a terminal attached, fails with "interactive import arrives in P3" (R-INT-002, R-FUNC-IMP-008). | Mandatory, internal |

### 2.4 User Characteristics

The vision's user classes apply. In the MVP the author is the porter, the repository maintainer and the first consumer; the success test is that the reference models, and at least three real models chosen at the end of the phase (one pure-Python, two MLflow), go from source to a tested, published package with no hand-written glue. Published packages need HTTPS artifact sources, so the MLflow models come from HTTPS URLs or a tracking server reached over HTTPS (local directories and loopback servers are for development only, design MVP-D-008).

**Shown on 2026-12-03.** The reference models pass the end-to-end suites (`tests/e2e/`). Three real models went from source to a tested package in the local archive, with no hand-written glue (a config file each), and then from the archive to a clean environment with the README's `uv tool install` command (on the tested Python, 3.12), `fetch` from their upstream HTTPS sources, and a passing `test`:

| Model | Source | Artifacts |
|-------|--------|-----------|
| `fashion-classifier`, pure Python (the PyTorch quickstart's FashionMNIST classifier, with the PyTorch CPU index) | a model directory and its config | the weights on Hugging Face, a `resolve/<commit>` URL |
| `iris-sklearn`, MLflow (`mlflow.sklearn`, MLflow 3.18, a named-column table in) | `runs:/57eae9fc…/model` on a public DagsHub tracking server | the logged model's files on DagsHub |
| `fashion-pytorch`, MLflow (`mlflow.pytorch`, MLflow 3.18, a tensor in) | `runs:/f73da7dd…/model` on the same server | the logged model's files on DagsHub |

The test found features 38 (the lock with an accelerator index), 39 (MLflow 3's logged models, and registered versions in both layouts) and 40 (the README's uv command and the tested Python). It also found two gaps: a transient HTTP error fails an import or a `fetch` with no retry (one 502 from DagsHub did), and a one-row CSV example file for a table input was rejected ("expected one row object"), so the example was written inline; feature 41 fixed the latter, and the former is planned for P2 (vision §2.6).

### 2.5 Assumptions and Dependencies

| # | Assumption / dependency | Impact if false |
|---|------------------------|-----------------|
| MVP-A1 | uv can resolve a dependency set for one target Python and platform into a `pylock.toml` (`uv pip compile -o pylock.toml`, design MVP-D-019), and install from it (`uv pip install`/`sync` with a pylock, experimental at the time of writing). Resolution is confirmed (feature 5); installing is confirmed in feature 6. | No fallback is kept ready (design MVP-D-019): feature 5 stops and the install format is decided again. |
| MVP-A2 | Pandera's `DataFrame[Schema]` works as a field type in pydantic v2 models and validates on construction, and its JSON Schema can be produced (D-015). | No fallback is kept ready (design MVP-D-015): feature 2 stops and the table kind is decided again. |
| MVP-A3 | MLflow 2.20–3.x pyfunc models load with `mlflow.pyfunc.load_model` from a local directory, and their `MLmodel` signature can be read without loading the model. | Import of that MLflow version is unsupported and fails clearly. |
| MVP-A4 | The reference models (design MVP-D-023) are small enough to keep in the repository or fetch from pinned URLs in CI (under 50 MB in total). | CI fetches them once and caches them. |

### 2.6 Apportioning of Requirements

Every vision requirement tagged `MVP` is assigned to at least one feature below; a requirement split across features names, in its §3 acceptance criteria and Feature column, the features that implement its parts, and is done when all of them are merged. A feature branch is `mvp-<feature>`; its first commit names the requirement IDs it implements, and whatever it settles goes back into this document and the MVP SDD in the same branch ([CONTRIBUTING.md](../../CONTRIBUTING.md#feature-branches)). Features are built in this order; a later feature may start once the features it builds on are merged.

| # | Feature | Builds on | Requirements | Status |
|---|---------|-----------|--------------|--------|
| 1 | `mvp-poc` | — | R-POC-001, R-POC-002 | done |
| 2 | `mvp-spec` | 1 | R-INT-010 (spec validation), R-FUNC-SPEC-001–012, R-FUNC-SPEC-014–020, R-REUSE-001 | done |
| 3 | `mvp-config` | 2 | R-FUNC-PKG-004 (the config subclasses), R-FUNC-CFG-001–003, R-FUNC-CFG-005, R-FUNC-CFG-008, R-FUNC-IMP-010–012, R-INT-002, R-INT-004, R-INT-005 | done |
| 4 | `mvp-import` | 3 | R-FUNC-SPEC-010 (`entry`, `artifact_paths`), R-FUNC-IMP-010 (the user-defaults level), R-FUNC-IMP-012 (the `env:` lines import prints), R-FUNC-SPEC-012 (example files at import), R-INT-001 (import, `spec validate`), R-FUNC-IMP-001–007, R-FUNC-IMP-009, R-FUNC-IMP-013, R-FUNC-IMP-014, R-FUNC-IMP-019, R-SEC-002 | done |
| 5 | `mvp-package` | 4 | R-INT-001 (`package`), R-FUNC-PKG-001, R-FUNC-PKG-003, R-FUNC-PKG-004, R-FUNC-PKG-015, R-FUNC-PKG-020, R-FUNC-CFG-004, R-FUNC-CFG-006 | done |
| 6 | `mvp-runtime` | 5 | R-FUNC-CFG-001, R-FUNC-CFG-002, R-FUNC-CFG-003, R-FUNC-CFG-008 (in generated packages), R-FUNC-SPEC-007 (pipeline batching), R-FUNC-SPEC-014, R-FUNC-SPEC-015 (request checks), R-FUNC-SPEC-018 (`--input-file`), R-INT-010, R-INT-011, R-INT-020–023, R-FUNC-PKG-002 (no `servemi*` import; the clean-install check is feature 7), R-FUNC-PKG-012, R-FUNC-PKG-013, R-FUNC-INF-001–011, R-FUNC-INF-013, R-FUNC-INF-014, R-PERF-001, R-SEC-001, R-REL-002–004, R-OBS-001, R-OBS-002, R-BUILD-002, R-COMP-001, R-COMP-002 | done (R-INT-026, R-FUNC-PKG-005's `[pinned]` markers, R-ML-001, R-COMP-003 and MVP-OPEN-004 moved to feature 12, MVP-D-032) |
| 7 | `mvp-test` | 6 | R-INT-001 (`package test`, `import-and-package`), R-FUNC-PKG-016, R-FUNC-PKG-018, R-FUNC-PKG-002 (the clean-environment install) | done (the deb and REST parts of R-FUNC-PKG-016 are features 10 and 11) |
| 8 | `mvp-archive` | 7 | R-FUNC-REPO-005 (wheels and `serve`), R-FUNC-REPO-006, R-INST-002 | done (debs: feature 10) |
| 9 | `mvp-mlflow` | 7 | R-FUNC-IMP-001, R-FUNC-IMP-002 (the `mlflow` source), R-FUNC-IMP-020 | done |
| 10 | `mvp-deb` | 7 | R-FUNC-PKG-016 (testing debs), R-FUNC-REPO-005 (publishing debs), R-FUNC-PKG-004 (deb extends python), R-FUNC-PKG-007, R-FUNC-PKG-017, R-COMP-002 (deb copyright file) | done |
| 11 | `mvp-rest` | 10 | R-FUNC-PKG-016 (testing REST debs), R-FUNC-PKG-004 (rest extends deb), R-FUNC-INF-004, R-FUNC-INF-005, R-OBS-002 (REST parts), R-REL-001, R-FUNC-PKG-009, R-INT-024, R-INT-023 (the wire-format conformance test), R-SEC-003 | done |
| 12 | `mvp-release` | 8–11 | R-INT-026 (docstrings), R-INT-023 (the wire-format page), R-FUNC-PKG-005 (`[pinned]` markers), R-ML-001 and R-COMP-003 (the model card), MVP-OPEN-004 (pickles), R-FUNC-CFG-001 (the generated config page), R-INST-001, R-BUILD-001, R-MAINT-001–003, R-FUNC-PKG-003, R-REL-003 and R-COMP-001 (the CI parts), R-PORT-001, R-PORT-002, R-COST-001, R-CM-001, R-CM-003 | done |
| 13 | `mvp-mlflow-config` | 12 | R-FUNC-IMP-020 (a model without a signature, found by the §2.4 test on a public server) | done |
| 14 | `mvp-scalar-tensor` | 13 | R-FUNC-SPEC-014, R-FUNC-IMP-020 (a scalar output, found by the §2.4 test on a public model) | done |
| 15 | `mvp-shape-literals` | 14 | R-FUNC-IMP-019 (numpydantic's `Shape[L[n], int]` form, found by a user's model) | done |
| 16 | `mvp-init-signature` | 15 | R-FUNC-SPEC-010, R-FUNC-IMP-019 (the error for artifacts with an `__init__` that can't take them; the vision's R-FUNC-IMP-025 is P3) | done |
| 17 | `mvp-artifact-suggestion` | 16 | R-FUNC-SPEC-009, R-FUNC-IMP-019 (a relative `Path` default in `artifact_paths` suggests the artifact's source, checksum and size) | done |
| 18 | `mvp-example-suggestion` | 17 | R-FUNC-SPEC-012, R-FUNC-IMP-006, R-FUNC-IMP-014 (a suggested example for a complete IO, its files in the failed workspace; the multi-dimension string shape fix) | done |
| 19 | `mvp-authors-suggestion` | 18 | R-FUNC-IMP-006, R-FUNC-IMP-007 (a missing `metadata.authors` suggests the shape of the list) | done |
| 20 | `mvp-venv` | 19 | R-FUNC-IMP-019, R-FUNC-IMP-006, R-FUNC-IMP-007 (`importer.venv` suggests `environment.python` and `environment.dependencies`; the vision's R-FUNC-IMP-027, finding a venv without being told, was P3: its model-directory half is feature 36) | done |
| 21 | `mvp-suggested-alignment` | 20 | R-FUNC-IMP-007 (commented lines of the suggested config start in column 0) | done |
| 22 | `mvp-io-descriptions` | 21 | R-FUNC-SPEC-020, R-FUNC-IMP-005 (an undescribed input or output is an explicit `null`, with a warning; the vision's R-FUNC-SPEC-021 is P3; R-FUNC-IMP-028 followed in feature 37) | done |
| 23 | `mvp-lean-dependencies` | 22 | R-FUNC-PKG-002, R-FUNC-PKG-005 (a generated package asks only for the libraries it uses: no numpydantic) | done |
| 24 | `mvp-open-ranges` | 23 | R-FUNC-PKG-005 (the generated code's requirements have a lower bound and no upper one, with tests of a python, a tensor and a table package at the lowest bounds) | done |
| 25 | `mvp-lowest-pythons` | 24 | R-FUNC-PKG-005, R-PORT-002 (the lowest bounds checked on Python 3.11 to 3.15: `pandera>=0.27.0`; the MLflow importer suggests `pandas>=2.2.2`; the repo's dev group has no upper bounds) | done |
| 27 | `mvp-example-paths` | 18 | R-FUNC-SPEC-012 (a relative example file in a config is read from the config's directory first, then the model directory), R-FUNC-IMP-006 | done |
| 28 | `mvp-example-carry` | 27 | R-FUNC-IMP-014, R-FUNC-SPEC-012 (a failed run keeps the example files found beside a config or at an absolute path, so its suggested config can be passed back; a stopgap until P2's IO groups, vision R-FUNC-IMP-029) | done |
| 29 | `mvp-local-runtime` | 28 | R-FUNC-PKG-005, R-FUNC-PKG-002 (the lock finds `servemi-spec` and `servemi-inference-runtime` as wheels built from the checkout ServeMI is installed from, with their source hash as a lock input, and the container tests mount them; a stopgap until the MVP release publishes them) | done |
| 26 | `mvp-inference-runtime` | 25 | R-FUNC-PKG-002 (a generated package imports one runtime library instead of carrying copies of its files), R-FUNC-PKG-005, R-COMP-001; the wrapper's `predict` and `predict_batch` are rendered, typed and straight-line | done |
| 30 | `mvp-package-clarity` | 29 | R-FUNC-PKG-002, R-INT-022, R-INT-026, R-FUNC-INF-010, R-INT-021 (the generated `Model` is a plain class whose steps are written out in the package; the command line is `argparse` in the package's `cli.py`; the same names in every package; the model-card pointer on `Model` only; the artifact manifest is `_artifacts.json`; design MVP-D-054–056) | done |
| 31 | `mvp-codec` | 30 | R-INT-023, R-FUNC-INF-006, R-FUNC-SPEC-014, R-FUNC-SPEC-023 (the IO classes check in-memory values with ServeMI's own `Tensor` and `Table` and are pydantic-strict; one spec-wide `io.casting`, `safe` or `exact`; the JSON codec alone knows the wire format, now numpydantic's round-trip form for tensors and Pandera's records for tables; MVP-D-057, vision D-062) | done |
| 32 | `mvp-config-names` | 30 | R-FUNC-CFG-001, R-FUNC-CFG-003 ("config", the vocabulary's word for every configuration scope, replaces "settings" in the code and the documents, the spec-provenance key `importer_config` and the guide's `config.md`; only pydantic-settings' own names keep the word; MVP-D-058) | done |
| 33 | `mvp-package-prefix` | 32 | R-FUNC-SPEC-011, R-FUNC-REPO-004, R-INT-022 (every name a package derives from its package name, its distribution, import name, command, deb and system paths, is prefixed `servemi-model-`; `package.name` stays the bare name; a model named `servemi` needs another environment prefix; MVP-D-059, vision D-063) | done |
| 34 | `mvp-command-names` | 33 | R-INT-001, R-FUNC-IMP-001, R-FUNC-PKG-018, R-FUNC-PKG-020 (`servemi package <packager> <spec>` and `servemi import-and-package <importer> <packager> <ref>` take the packager as a word, as `import` takes the importer; each importer and packager is also a command named after its distribution; MVP-D-060, vision D-064) | done |
| 35 | `mvp-help-config` | 34 | R-FUNC-CFG-001, R-FUNC-CFG-008, R-INT-005 (each command's `--help` lists only the ServeMI config it reads; the others are still accepted; MVP-D-063) | done |
| 36 | `mvp-venv-detect` | 35 | R-FUNC-IMP-027 (a `.venv` or `venv` in the model's directory is found, logged and written into the suggested config as `importer.venv`; the active environment stays P3; MVP-D-064) | done |
| 37 | `mvp-suggested-templates` | 36 | R-FUNC-IMP-028, R-FUNC-IMP-007 (the suggested config shows a commented `# template` entry for every empty or unset structure, the long form beside a short one and every kind of an IO field; MVP-D-065) | done |
| 38 | `mvp-accel-index` | 37 | R-FUNC-PKG-015, R-FUNC-PKG-005, R-INST-002 (with an accelerator index the lock takes only the index table's packages from it and the rest from PyPI; the README's uv command adds `--index-strategy unsafe-best-match`; found by the §2.4 test on a PyTorch model; design MVP-D-066) | done |
| 39 | `mvp-mlflow3` | 38 | R-FUNC-IMP-020, R-FUNC-IMP-001 (`runs:/` and `models:/` references for models logged with MLflow 2 and MLflow 3: logged models, and registered versions whose source is a logged model or a run's artifact URI; found by the §2.4 test on DagsHub; design MVP-D-067) | done |
| 40 | `mvp-install-python` | 39 | R-FUNC-PKG-005, R-INST-002 (the README's uv command names the tested Python, since uv ignores `Requires-Python` upper bounds and the `[pinned]` markers then skip every pin; found by the §2.4 test; design MVP-D-068) | done |
| 41 | `mvp-table-example-row` | 40 | R-FUNC-SPEC-012 (a table example file is its one row, since an example is one item; found by the §2.4 test; design MVP-D-069), with follow-ups to feature 40 (R-INST-002's command, pipx's `--python`) | done |
| 42 | `mvp-pypi` | 41 | R-BUILD-001, R-INST-001 (the first release: the CLI distribution is `servemi-cli`, since PyPI refused `servemi`; the first run of CI found abbreviated flags refused on Python 3.11 and 3.12, the offline check's old `servemi package` syntax and command name, and a determinism check that compared locks naming two temporary directories; design MVP-D-070) | done |

Features 8, 9 and 10 can proceed in parallel once feature 7 is merged; feature 11 follows feature 10. The phase is done when every feature is merged into `mvp` and the success test of §2.4 has been demonstrated.

## 3. Requirements

Each table lists the vision requirements of one group that are tagged `MVP`. The statement is the vision's; this document adds only the **MVP acceptance criteria**. Where a vision requirement is tagged with several phases, only its MVP part is in scope. Verify: T = Test, A = Analysis, I = Inspection, D = Demonstration. "Feature" is the §2.6 number.

### 3.1 External Interfaces

#### 3.1.1 User Interfaces

| Vision ID | MVP acceptance criteria | Verify | Feature |
|-----------|-------------------------|--------|---------|
| R-INT-001 | `servemi --help` lists `import <importer>`, `package <packager>`, `package test`, `import-and-package <importer> <packager>` and `spec validate`, then a paragraph naming the commands of the distributions (`servemi-import-python`, `servemi-package-deb`, …), and nothing else; `migrate` is absent. Every command runs with only flags and files, and each is exercised by the end-to-end suite. | T | 4, 5, 7 |
| R-INT-002 | Every command completes with stdin closed (`< /dev/null`). `servemi import … -i` writes nothing and exits 2: without a terminal with the vision's "--interactive needs a terminal; run without -i for an automatic import", with one with "interactive import arrives in P3" (MVP-CON-4). | T | 3 |
| R-INT-004 | Every validation error names the full field path in dotted form with list indexes (`io.inputs.image.shape[1].max`) and the expected value or type. Tests cover a wrong type, a missing field, an unknown field and an out-of-range value, for a spec, a package config and a ServeMI setting (where a kind can't occur, the nearest one: a ServeMI setting always has a default, so it has no missing field; a package config has no numeric bound, so a value outside its allowed set stands for out of range). Level names in errors are P3. | T | 3 |
| R-INT-005 | Flags for spec and package-config fields work (`--metadata.version 1.2.0`, `--io.parameters.top-k.default 3`) but are absent from `--help`; `--help` shows the command's options and, after them, the ServeMI config that command reads and the running importer's config as flags (design MVP-D-029, MVP-D-063). Kebab-case flags map to snake_case fields; a snake_case flag is rejected naming its kebab-case form. The docs page explaining them exists (hand-written in the MVP; the spec reference, R-MAINT-002, lists the fields). | T, I | 3 |

#### 3.1.2 Hardware Interfaces

| Vision ID | MVP acceptance criteria | Verify | Feature |
|-----------|-------------------------|--------|---------|
| R-INT-010 | The spec's `environment.devices` accepts only `[cpu]` in the MVP; `cuda` fails validation with "device class 'cuda' arrives in P3" and any other value with "unknown device class '<x>' (expected cpu)" (feature 2, design MVP-D-028). The spec has no field for VRAM or RAM. Generated packages accept only `device: cpu` (feature 6). | T | 2, 6 |
| R-INT-011 | A model that declares `inference_args.device` receives `"cpu"`; setting `inference_args.device` through any level fails naming `device` as the setting to use; `device: cuda` fails with the P3 message. | T | 6 |

#### 3.1.3 Software Interfaces

| Vision ID | MVP acceptance criteria | Verify | Feature |
|-----------|-------------------------|--------|---------|
| R-INT-020 | `<pkg> predict` reads a request from stdin, or from `--input-json <path>`, and writes exactly one JSON document to stdout. Every log line goes to stderr; a test runs a model that prints to stdout and checks the response is still valid JSON. | T | 6 |
| R-INT-021 | Exit codes, documented in the generated README and `--help`: 0 success, 1 internal error, 2 invalid input or usage, 3 model error (an exception from the model's code), 4 environment or setup error (missing or unverified artifacts, bad config, unusable hardware). Each code has a test. | T | 6 |
| R-INT-022 | The generated package exposes `Model`, `Config` and `Inputs`, `Params`, `Outputs` and their batch forms from its top-level module, under the same names in every package (design MVP-D-056). `predict` and `predict_batch` accept only those classes (a `dict` fails with a `TypeError` naming the class to use). `Model(**fields)` reads no config file and no config env var, which a test checks by setting known config to invalid values in both (unknown names fail in the CLI and `from_env`, R-FUNC-CFG-008); `from_env` reads them. | T | 6 |
| R-INT-023 | The wire format has a written specification in the docs, with a `wire_format: "1"` version, the single-item and batch forms, tensors as `{"type": "numpy", "dtype", "shape", "value"}` with `value` nested as `shape` says, tables as lists of row objects, and errors (design MVP-V-012). The CLI, serve sessions, the examples `test` reads and REST pass the same conformance tests; the Python API takes and returns in-memory values and rejects the wire form (MVP-D-057). | I, T | 6, 11, 12 |
| R-INT-024 | The REST server answers `POST /predict`, `POST /predict_batch`, `GET /health` (200 once the model is loaded, 503 while loading) and `GET /metadata` (R-OBS-002's fields). `GET /openapi.json` is FastAPI's document; a test checks that its request and response schemas equal ServeMI's exported JSON Schema for both forms. | T | 11 |
| R-INT-026 | A test generates the reference packages and checks with `inspect.getdoc` that `Model`, `predict`, `predict_batch`, `from_env`, `Inputs`, `Params` and `Outputs` have docstrings containing: the model description (and, on `Model` only, a pointer to the README's model card), each field's name, kind, type, shape and bounds, each parameter's default, each field's description, the batching note, and a call example (the wrapper, `predict` and `predict_batch` have one, `from_env` its first two lines, a class none). The call example in the docstring runs in a doctest against the reference model (the tensor and table models; the python-kind one is checked as text because it prints). | T | 12 |

### 3.2 Functional

#### 3.2.1 Spec (R-FUNC-SPEC)

| Vision ID | MVP acceptance criteria | Verify | Feature |
|-----------|-------------------------|--------|---------|
| R-FUNC-SPEC-001 | The spec schema (design MVP-V-002) has every top-level field the vision lists. Spec files load with the strict YAML loader (duplicate keys and unknown tags fail); `servemi-spec` round-trips every corpus spec through YAML and JSON unchanged. The CLI rejects a `.json` spec path with "spec files are YAML". | T | 2 |
| R-FUNC-SPEC-002 | A corpus of at least 40 invalid specs (missing fields, unknown fields, inconsistent references, out-of-range values) is each rejected with an error naming the field; every valid corpus spec passes. No packager module defines a default for a spec field (checked by inspection of `servemi-package-*`). | T, I | 2 |
| R-FUNC-SPEC-003 | ServeMI 0.x writes and requires `servemi_spec: "0"`; any other value or a missing one fails with "this ServeMI reads spec version 0; re-import the model" (`servemi migrate` arrives in P6). | T | 2 |
| R-FUNC-SPEC-004 | `io.inputs` and `io.outputs` are non-empty mappings with unique names matching `^[a-z][a-z0-9]*(_[a-z0-9]+)*$` that are not Python keywords; the same rule applies to parameter, inference-arg and artifact names, while table columns may be any non-empty string (design MVP-D-005). Wire, `Inputs`, `Outputs` and REST use the same names (conformance test). | T | 2 |
| R-FUNC-SPEC-005 | `kind` is one of `tensor`, `table`, `python` on every input and output; parameters and inference args have no `kind`; a tensor or table inside a python-kind schema is rejected. | T | 2 |
| R-FUNC-SPEC-006 | Parameters are a mapping name → schema (R-FUNC-SPEC-016) with a separate namespace: an input and a parameter may share a name. A parameter without `default` is required in every call. | T | 2 |
| R-FUNC-SPEC-007 | `io.batched` is required. For each kind the batch form is derived (tensor: leading `batch` dimension; table: rows; python: list) and exported. With `batched: false` the generated pipeline loops; with `true` a single item becomes a batch of one and is unwrapped after. Both paths have tests with each kind. | T | 2, 6 |
| R-FUNC-SPEC-008 | `environment` has `python` (a PEP 440 specifier that admits at least one supported CPython and nothing below 3.11, design MVP-D-007), `dependencies` (PEP 508 requirements, each with a version range: a bare name, URLs, local versions and environment markers are rejected), `devices`, optional `index` (an `https://` URL, allowed only when a dependency is in the accelerator index table, design MVP-V-002, MVP-V-005) and optional `name`. `system.apt` and `system.conda` exist and must be empty in the MVP ("arrives in P3"/"P5"). | T | 2 |
| R-FUNC-SPEC-009 | Each artifact has `source` (`https://` URL, `bundled`, or a development source: a local path, a `file://` URL or an `http://` URL to a loopback host, design MVP-D-008), `sha256` (64 lowercase hex), `size` (bytes, > 0) and, for `bundled`, `path` (relative to the workspace's `bundled/`). **Bundled cap:** each bundled file, examples included, is at most 10 MiB, and all bundled files of one spec together at most 50 MiB. A development source makes `servemi package` warn that the package is for development only, and `servemi-archive` refuse it. `s3://`, `gs://`, `hf://` fail with "<scheme> sources are not implemented yet". Groups are a mapping name → {files: …}, each file with a relative path. | T | 2 |
| R-FUNC-SPEC-010 | `model.code.dir`, `model.code.entry` (`module:Class`, pure Python only) and `model.code.steps` (the steps module, always present) are required as applicable. `artifact_paths` fields equal the spec's artifact and group names exactly (a missing or extra name fails, naming it). | T | 2, 4 |
| R-FUNC-SPEC-011 | `metadata.name` matches `^[a-z][a-z0-9]*(-[a-z0-9]+)*$` and has at most 64 characters; `environment.name` the same pattern with at most 16. `metadata` requires `name`, `version` (PEP 440), `description`, `authors` (at least one), `license` (an SPDX expression) and `source`; `tags` is optional (written as `[]` when there are none; "optional" in the spec always means an explicit empty or `null` value, design MVP-V-002). A package derived from `metadata.name` is the distribution `servemi-model-<package.name>` with the same prefix on its module, command, deb and system paths, and `package.env_prefix` may not be `SERVEMI` (MVP-D-059). | T | 2 |
| R-FUNC-SPEC-012 | `examples` has at least one entry. Inline values or `{file, sha256}` per input; files are `.npy` or `.safetensors` (tensors; a config file may give an absolute path inside the specs directory, which import copies into the workspace and records as `examples/<name>`, design MVP-D-044), `.json` (python), `.parquet` or `.csv` (tables). A relative path is read from the directory of the config file that gives it, then from the model directory (design MVP-D-051). `tolerance` has `atol` and `rtol`, defaults 0. An example file over the bundled cap fails import with the hint text. An example is one item, so a table file holds one row, given as one row object; a file with another number of rows fails that example when it runs, naming the file and its row count (design MVP-D-069). | T | 2, 4, 41 |
| R-FUNC-SPEC-014 | Tensor `dtype` is one of `bool`, `uint8`, `int8`, `int16`, `int32`, `int64`, `float16`, `float32`, `float64`; `shape` lists, after the batch dimension, an integer or `{name, min, max}` per dimension with `1 ≤ min ≤ max`. Requests outside the bounds fail naming the dimension. | T | 2, 6 |
| R-FUNC-SPEC-015 | Table columns have a name and one of the scalar types `bool`, `int`, `float`, `str`, `datetime`, `date`, plus optional `nullable` (default false). JSON tables are lists of row objects; a row with a missing or extra column fails naming it. | T | 2, 6 |
| R-FUNC-SPEC-016 | Exactly the keywords of design MVP-D-004 are accepted; each other keyword (e.g. `oneOf`, `additionalProperties: true`, `patternProperties`) is rejected naming the field and keyword. For every python-kind schema in the corpus, the generated model's `model_json_schema()`, compared without `title` keys (design MVP-D-004), equals the stored schema (round-trip test). | T | 2 |
| R-FUNC-SPEC-017 | `servemi-spec` exports the JSON Schema (draft 2020-12) of the request and response in both forms; the export validates the reference examples with an independent validator (`jsonschema`). | T | 2 |
| R-FUNC-SPEC-018 | `bytes` use standard base64 with padding (RFC 4648 §4); URL-safe or unpadded input is rejected. `--input-file <field>=<path>` fills a bytes field from a file and fails for a field that isn't bytes. | T | 2, 6 |
| R-FUNC-SPEC-019 | `integrity.spec` is the sha256 of the RFC 8785 canonical JSON of the spec without `integrity`; `integrity.code` maps each file under `code/` (POSIX path relative to it) to its sha256. Changing a comment or indentation in `spec.yaml` passes; changing any value, adding or removing a code file, or editing one fails `spec validate` and `servemi package`, naming what changed. | T | 2 |
| R-FUNC-SPEC-020 | `description` is accepted on every input, output, parameter, inference arg and record field (at most 1000 characters, plain text). Missing descriptions don't fail anything; they show as "(no description)" in docstrings. Import writes an undescribed input or output as `description: null` and warns once for each (design MVP-D-048). | T | 2, 22 |
| R-FUNC-SPEC-023 | `io.casting` is `safe` or `exact`; import writes `safe` as a default. Under `safe` a tensor given as a list, a tuple, a number or an array of another dtype is cast when `np.can_cast(…, "safe")` allows it and refused naming both dtypes otherwise, except that a bool never becomes a number (a bool array for a numeric dtype is refused saying it is never cast to a number), and a `float` table column also takes integers but never a bool; under `exact` anything but a numpy array (or scalar) of the declared dtype is refused, saying `io.casting is exact`. Under `exact` a table's columns must have their declared pandas dtypes. Python-kind values are taken as they are under both (`"1"` is not an `int`). The rule applies to inputs and outputs. A plain list of Python floats is refused for a `float32` field under `safe` (numpy makes it `float64`). | T | 31 |

#### 3.2.2 Import (R-FUNC-IMP)

| Vision ID | MVP acceptance criteria | Verify | Feature |
|-----------|-------------------------|--------|---------|
| R-FUNC-IMP-001 | `servemi import python <dir>` and `servemi import mlflow <ref>` exist; any other source fails with "no importer '<x>'; available: python, mlflow". `servemi import mlflow` without `servemi-import-mlflow` installed fails with "no importer 'mlflow' installed; install servemi-import-mlflow (`uv tool install servemi-cli --with servemi-import-mlflow`, or `pip install servemi-import-mlflow`)" (design MVP-V-001). `servemi-import-python <dir>` and `servemi-import-mlflow <ref>` do the same (MVP-D-060). | T | 4, 9, 34 |
| R-FUNC-IMP-002 | Downloads go to `~/.cache/servemi/artifacts/sha256/<hash>` (design MVP-D-014). No MVP source publishes file hashes, so there is nothing to verify downloads against beyond the spec's own checksums. When a re-import's files differ from the previous successful run's checksums, import prints each changed artifact with old and new checksum, and continues. | T | 4, 9 |
| R-FUNC-IMP-003 | Import copies `*.py` and `py.typed` files (recursively, keeping the layout) into `code/`, warns per skipped file, and writes `code/_servemi_steps.py` (design MVP-D-009) for every model. Import never imports or runs the user code or the steps module (a test uses a module that raises on import). | T | 4 |
| R-FUNC-IMP-004 | The pure-Python importer extracts by static analysis of the code and its annotations only, never importing it (design MVP-D-010); a test extracts from code that uses a type alias, a re-exported class, an inherited field and a module-level constant as a bound. When a signature and an example disagree (e.g. dtype), import fails naming both sources and the field. | T | 4 |
| R-FUNC-IMP-005 | Every default applied is logged at info level as `default: <path> = <value> (<reason>)` and appears in the spec as an explicit value. The MVP defaults are listed in design MVP-V-005. | T | 4 |
| R-FUNC-IMP-006 | An automatic import with gaps exits 2, lists every missing field path in one error, and writes the incomplete suggested config. Without `metadata.name`, it writes nothing and lists the missing fields. | T | 4 |
| R-FUNC-IMP-007 | The suggested config has the header, live values, `# config:` references, the origin markers `# default`, `# user default`, `# env`, `# extracted`, `# suggested` lines, and empty missing fields on failure. The run's importer config fields are recorded in its `importer:` section (design MVP-D-012). Passing it back with `--config` reproduces the same spec and steps module (same `integrity.spec` and `integrity.code`); uncommenting an extracted IO line overrides it. | T | 4 |
| R-FUNC-IMP-009 | `spec-provenance.yaml` holds `meta` with the fields the vision lists (design MVP-V-005), including importer config and licence evidence. `generated_at` is unchanged when a re-import yields an identical spec. | T | 4 |
| R-FUNC-IMP-010 | Precedence and merge rule tests: each level overrides the one below; nested mappings merge by leaf; lists are replaced whole; `!replace` replaces a subtree; `[i]` and `__i__` index an existing element and fail beyond its end; duplicate keys and overlapping paths within one level fail naming both. | T | 3, 4 |
| R-FUNC-IMP-011 | Only the merged spec is validated: a lower level may be incomplete. Errors name the field path; levels in errors and the mixed-kind hint are P3. | T | 3 |
| R-FUNC-IMP-012 | `SERVEMI__SPEC__METADATA__VERSION=1.2.0` sets `metadata.version`, and import prints `env: metadata.version = 1.2.0 (SERVEMI__SPEC__METADATA__VERSION)`. An unknown `SERVEMI__SPEC__…` variable fails (R-FUNC-CFG-008). | T | 3, 4 |
| R-FUNC-IMP-013 | `spec.yaml` starts with the header line. `spec validate` exits 0 for a valid spec and 2 for a missing or mismatched integrity block, naming the spec checksum or each changed code file; `servemi package` rejects the same specs with the pointer to the suggested config. | T | 4 |
| R-FUNC-IMP-014 | Workspace names are UTC `YYYYMMDDTHHMMSSZ`; two imports within one second get a `-2` suffix. `latest` is a relative symlink. Failed runs are pruned to `import.keep_failed_workspaces` (default 5, oldest first, never the target of `latest`); successful runs are never pruned. `specs/.gitignore` contains `*`. A failed workspace holds only `spec-provenance.yaml` and `suggested-config.yaml`: no `code/` or `bundled/`, and an `examples/` folder only for the files of a suggested example (design MVP-D-044) and the example files a config gave from beside itself or by an absolute path, which the suggested config names by their workspace path (design MVP-D-052, a stopgap). | T | 4 |
| R-FUNC-IMP-019 | Tests import reference classes in each MVP shape (named arguments, an `inputs` class; a pydantic return, one annotated value, a plain `dict` with names from examples) and with each IO kind, and reject: a `dict` parameters annotation, a custom validator, a type outside the subset, an arbitrary class annotation. A tensor's shape is read in both of numpydantic's spellings, `Shape["3, 4"]` and `Shape[L[3], L[4]]` (`int` is a free dimension, a gap; design MVP-D-041). An annotation that is missing or can't be read statically becomes a gap named with its reason, and filling it in a config file completes the import; with `extract_io: false` a reference class imports from config and examples alone, its return shape given by `return_form` (design MVP-D-010). With `importer.venv` a virtual environment's Python version and the installed packages the code imports are suggested as `environment.python` (3.11 or later) and `environment.dependencies`, read from its files and never run; a path that isn't a venv fails naming the setting, and a venv that gives nothing to suggest warns (design MVP-D-046). | T | 4, 15, 16, 17, 20 |
| R-FUNC-IMP-027 | Without `importer.venv`, a pure-Python import reads the first of `.venv` and `venv` in the model's directory that has a `pyvenv.cfg`, logs "using the virtual environment at …; set importer.venv to choose another" and writes its path into the suggested config as an extracted `importer.venv`; a named `importer.venv` wins; the active environment (`$VIRTUAL_ENV`) is not looked at (P3). Everything else is as for `importer.venv` (design MVP-D-046, MVP-D-064). | T | 36 |
| R-FUNC-IMP-028 | The suggested config of an import has a commented line marked `# template` wherever a collection is empty or a field is unset (`tags`, `citation`, `environment.*`, `artifacts`, `model.inference_args`, `$defs`, `io.parameters`, `examples`), a line per kind (`python`, `tensor`, `table`) under `io.inputs` and `io.outputs`, and the long form beside each `shape`; each is a whole line with its `#` in column 0. A placeholder is not valid where the field has a format (`<name>` is no kebab name); a free-text field such as `citation` takes it as text (design MVP-D-065). | T | 37 |
| R-FUNC-IMP-020 | Reference MLflow models cover TensorSpec, named ColSpec, unnamed single-column ColSpec, `params`, and a bare output. Each output form of design MVP-D-011 is converted, a mismatched form fails naming both, and `unknown` normalises and logs the observed form once per process. `servemi import mlflow` works for a local directory, a `runs:/` URI and a `models:/` reference (a registered version, or `models:/m-<id>`) against a tracking server, for models logged in MLflow 2's layout and in MLflow 3's (design MVP-D-067). A model with no signature takes the inputs and outputs from the config, and its input form follows from the config's inputs (design MVP-D-039). | T | 9, 13, 39 |

#### 3.2.3 Packaging (R-FUNC-PKG)

| Vision ID | MVP acceptance criteria | Verify | Feature |
|-----------|-------------------------|--------|---------|
| R-FUNC-PKG-001 | `servemi package` rejects an incomplete spec, an incomplete package config, and either with a mismatched integrity block, with exit 2 and the field or checksum named. | T | 5 |
| R-FUNC-PKG-002 | The generated source passes `ruff format --check` and `ruff check` with the pinned ruff (design MVP-V-009) in CI, excluding only the copied user files in `_model/` (the generated steps module is checked). A generated package depends on one ServeMI distribution, `servemi-inference-runtime` (design MVP-D-050), and a test installs it into an environment whose only `servemi*` distributions are the runtime and the `servemi-spec` it needs, and runs `test`. | T | 6, 7, 26 |
| R-FUNC-PKG-003 | Generating twice from the same spec, package config, lock and ServeMI version, on two CI jobs on separate runners, gives byte-identical `src/` (compared file by file, apart from the two embedded provenance sidecars, which record the machine). The republish hash (`source_hash`) also leaves out `_servemi/build.json`, so a ServeMI upgrade alone doesn't change it. | T | 5, 12, 42 |
| R-FUNC-PKG-004 | `servemi-package-deb` depends on `servemi-package-python` and calls its generate step; `servemi-package-rest` likewise on `servemi-package-deb`. Each package config is a subclass of the one it extends; a test checks every field of the extended config is accepted by the extending one. | T, I | 3, 5, 10, 11 |
| R-FUNC-PKG-005 | The wheel's `Requires-Dist` equals the spec's ranges plus `servemi-inference-runtime>=0.1.0` (design MVP-V-008, MVP-D-050), all of which the lock also covers; the `[pinned]` extra pins every lock entry with `==` and a `python_full_version` marker for the target Python; neither has URLs, local versions or an index. The README has the two install commands, with the accelerator index when `environment.index` is set (the uv command also with `--index-strategy unsafe-best-match`, design MVP-D-066), the uv command names the tested Python with `--python <X.Y>` (design MVP-D-068), and the README states the tested combination. Both install paths are tested. | T | 12, 38, 40, 41 |
| R-FUNC-PKG-007 | MVP: noble on amd64. `apt install ./<pkg>.deb` on a clean noble container creates `/opt/<pkg>/`, installs from the lock, writes `/etc/<pkg>/config.yaml` only when absent, runs `fetch`, and puts `<pkg>` on `PATH`. Re-running the install (`dpkg-reconfigure`, reinstall after a failed postinst) succeeds; `apt purge` leaves nothing under `/opt/<pkg>`, `/etc/<pkg>` or the artifacts directory. The package source is required in the MVP package config (no default until ServeMI's index exists). | T | 10 |
| R-FUNC-PKG-009 | The REST deb depends on the model deb, has its own environment with FastAPI and uvicorn, and starts one serve session at start-up. Requests are serialised: a second request waits for the first. | T | 11 |
| R-FUNC-PKG-012 | Every generated Python package has `<mod>/tests/test_examples.py` with one test per example, runnable with `pip install "<pkg>[test]"` and `pytest --pyargs`. | T | 6 |
| R-FUNC-PKG-013 | `code/` is copied into `src/<mod>/_model/` with imports of the user's top-level modules rewritten to absolute imports under `<mod>._model`, on the same line (design MVP-V-009, MVP-D-017); `_examples/` holds the example files. A user module that imports a sibling by absolute name runs unchanged after rewriting. A pickle that names a user class by its original module loads, and the alias is gone once `load` returns (design MVP-D-038). | T | 6 |
| R-FUNC-PKG-015 | The lock stage writes `pylock.toml` with a `[tool.servemi]` table recording the resolution inputs and their hash (design MVP-D-019). A second run with the same inputs reuses the earlier run's lock without resolving (no network: tested offline). `--lock` with a matching hash is used, with a different hash fails with "stale lock: <which input changed>". With an accelerator index, only the dependencies in the index table come from it and every other package from PyPI (design MVP-D-066). | T | 5, 38 |
| R-FUNC-PKG-016 | `servemi package test` creates a new virtual environment with uv (no ServeMI in it), installs the distributable from the lock, runs `fetch` and `test`, and writes `test-result.yaml` (design MVP-V-011). A failing example gives `failed` and exit 3; a deb tested with no container runtime gives `not tested` and exit 4, never 0. (A spec whose device classes CI lacks can't occur while the MVP is `cpu` only; that path is tested with a stubbed hardware check.) | T | 7, 10, 11 |
| R-FUNC-PKG-017 | The private interpreter under `/opt/<pkg>/python/` (no venv, design MVP-V-014) has `EXTERNALLY-MANAGED` in its stdlib directory, and `pip install x` with that interpreter fails with the message pointing to the Python package. The README and deb description state the supported interfaces. | T, I | 10 |
| R-FUNC-PKG-018 | `servemi import-and-package python python <dir>` gives the same spec, package run contents (apart from timestamps) and test result as the three commands run one after another. | T | 7 |
| R-FUNC-PKG-020 | Run directories, `latest`, retention (`packaging.keep_failed_runs`, default 5) and `packages/.gitignore` behave as for spec workspaces (R-FUNC-IMP-014's tests, applied to package runs). The sidecar records the spec name and `integrity.spec`. | T | 5 |

#### 3.2.4 Inference (R-FUNC-INF)

| Vision ID | MVP acceptance criteria | Verify | Feature |
|-----------|-------------------------|--------|---------|
| R-FUNC-INF-001 | `<pkg> predict < req.json` and `<pkg> predict --batch < batch.json` return the reference examples' expected responses within tolerance. | T | 6 |
| R-FUNC-INF-002 | A serve session sends a `ready` frame after loading, answers 1000 mixed single and batch requests in order, and exits 0 within 1 s of stdin closing (design MVP-V-010). | T | 6 |
| R-FUNC-INF-003 | Four sessions (two models, one of them twice with different runtime config) run concurrently and each returns its own results; no file, port or lock is shared. | T | 6 |
| R-FUNC-INF-004 | An invalid request never reaches the model (a test model raises if called) and gives an error naming the field, with exit 2 in the CLI, an error frame in sessions and 422 in REST. | T | 6, 11 |
| R-FUNC-INF-005 | Single and batch calls are tested through the CLI, the Python API, sessions and REST, for each IO kind. | T | 6, 11 |
| R-FUNC-INF-006 | MVP: the JSON codec only. `codec` is a runtime setting whose only valid value is `json`; the session frame header carries `application/json`. | T | 6 |
| R-FUNC-INF-007 | `fetch` downloads every artifact and verifies it; `predict` with a missing artifact exits 4 with "run `<pkg> fetch`". A test with the network blocked after `fetch` passes (R-REL-003). | T | 6 |
| R-FUNC-INF-008 | Default artifacts directory `$XDG_CACHE_HOME/<pkg>/<version>/`; `<PREFIX>__ARTIFACTS_DIR`, `--artifacts-dir` and the config file each override it; `fetch`, `test` and `predict` resolve the same path (test with each source). | T | 6 |
| R-FUNC-INF-009 | `test` prints one line per example (`PASS <name>` or `FAIL <name>`) to stdout and exits 0 only when all pass; `servemi package test` reads these lines. On a mismatch it prints expected and actual values and the observed output schema as a `# suggested` YAML snippet. | T | 6 |
| R-FUNC-INF-010 | The CLI module contains no prediction logic: a test patches the package wrapper's `predict` and checks the CLI calls it. Every value-setting option is a config field. | T, I | 6 |
| R-FUNC-INF-011 | `fetch --artifact weights=./w.safetensors` uses the local file after verifying it; a wrong checksum fails. When every source fails, the error lists each source tried and the expected sha256. Each fallback is logged at warning level. | T | 6 |
| R-FUNC-INF-013 | With `cpu`-only devices, a CUDA build of torch installed gives one warning from `fetch` and the constructor, naming the package and the CPU index command. Inconsistent accelerator builds (CPU torch, CUDA torchvision) warn the same way. | T | 6 |
| R-FUNC-INF-014 | The manifest lists, per artifact, the upstream URL then `<archive>/artifacts/sha256/<hash>`; bundled artifacts have only their package path. `artifact_sources` entries are tried first. `file://`, `https://` and loopback `http://` (design MVP-D-008) work; other schemes fail as not implemented. | T | 6 |

#### 3.2.5 Repositories (R-FUNC-REPO)

| Vision ID | MVP acceptance criteria | Verify | Feature |
|-----------|-------------------------|--------|---------|
| R-FUNC-REPO-005 | `servemi-archive publish <dist>` adds a wheel to `simple/` (a valid PEP 503 index: `uv pip install --extra-index-url file://…/simple <pkg>` works) and a deb to `apt/` (a flat, unsigned repository usable with `deb [trusted=yes] file:/… ./`). It refuses a distributable with no `test-result.yaml`, a non-passing one, or one whose hash differs. `servemi-archive serve` writes a compose file for nginx serving the archive read-only, and prints the command to start it. | T, D | 8, 10 |
| R-FUNC-REPO-006 | MVP: local archive. Publishing copies each upstream artifact into `artifacts/sha256/<hash>` once (a second package sharing it adds nothing), verifying the checksum first. A package then fetches from the mirror when the upstream URL is unreachable (test with the upstream blocked). | T | 8 |

#### 3.2.6 Configuration (R-FUNC-CFG)

| Vision ID | MVP acceptance criteria | Verify | Feature |
|-----------|-------------------------|--------|---------|
| R-FUNC-CFG-001 | ServeMI's config (`servemi.config`, with the importers' config in `servemi.importer_config`, design MVP-D-029) and every generated package's config fields are each defined in one config module, and the docs' config reference is generated from it in the MVP (field, type, default, env var, description). | I | 3, 6, 12 |
| R-FUNC-CFG-002 | Tests of the precedence order for ServeMI and a generated package, including the XDG variables; `SERVEMI__…` and `<PREFIX>__…` names; prefix derivation (`knn-model-v2` → `KNN_MODEL_V2`); a package-config prefix containing `__` or lowercase letters is rejected. | T | 3, 6 |
| R-FUNC-CFG-003 | A test tries to set each scope's fields from the wrong scope (e.g. `device` in a spec, `install_root` in runtime config) and expects each to fail naming the right scope. | T | 3, 6 |
| R-FUNC-CFG-004 | The package-config stage writes the three files into the run; a hand edit to a run's `package-config.yaml` makes `servemi package test` and `servemi-archive publish` of that run fail on its integrity block, and so does passing such a file back with `--package-config`; an incomplete package config fails listing every gap. | T | 5 |
| R-FUNC-CFG-005 | `target.python` in a package config (design MVP-V-003) must be a version (e.g. `"3.12"`) inside the spec's `environment.python`, else it fails naming the range. No package-config field shares a path with a spec field, apart from each document's own `integrity` block. | T | 3 |
| R-FUNC-CFG-006 | `SERVEMI__PACKAGE__DEB__RELEASE=noble` sets the field; precedence as for import; the package-config sidecar holds `meta`. | T | 5 |
| R-FUNC-CFG-008 | An unknown `SERVEMI__X`, `SERVEMI__SPEC__X` or `<PREFIX>__X` fails every command and a generated package's CLI and `from_env`, naming the variable (the plain constructor reads no env vars, R-INT-022); `SERVEMI__ENV__REJECT_UNKNOWN=false` turns it into a warning. There is no rename table during 0.x. | T | 3, 6 |

### 3.3 Quality of Service

| Vision ID | MVP acceptance criteria | Verify | Feature |
|-----------|-------------------------|--------|---------|
| R-PERF-001 | On the CI runner, for the trivial reference model with the JSON codec, the median added latency of a session request over a direct `predict` call is at most 50 ms, over 500 requests after 20 warm-up requests, with no CI-specific margin (design MVP-D-027). | T | 6 |
| R-SEC-001 | Every artifact is checked against its sha256 before the model is loaded, bundled ones included; a flipped byte fails with exit 4 naming the artifact. | T | 6 |
| R-SEC-002 | Loading or validating a spec imports no user code (test with a code module that raises on import). The docs' security page says when user code runs. | T, I | 4 |
| R-SEC-003 | The REST server binds `127.0.0.1:8000` by default (`host`, `port` config); the README and the deb description say there is no authentication. | T, I | 11 |
| R-REL-001 | Killing the model process mid-request gives the session client a "serve session exited (code n)" error; a new session starts normally (no stale file or socket). | T | 11 |
| R-REL-002 | A missing artifact, a corrupted artifact and a missing dependency each fail at start-up with exit 4 and a message naming the cause. | T | 6 |
| R-REL-003 | After `fetch`, `predict`, `serve --stdio` and `test` succeed in a network namespace with no network. | T | 6, 12, 42 |
| R-REL-004 | A model that writes to stdout during load and predict doesn't corrupt the session stream; the client drains stderr continuously (a model logging 10 MB to stderr doesn't block); the session exits when its parent is killed (`PR_SET_PDEATHSIG`). | T | 6 |
| R-OBS-001 | `log.level` and `log.format` (`text`, `json`) config; logs go to stderr only. | T | 6 |
| R-OBS-002 | `--version` prints the package version, `servemi_spec`, `metadata.version`, the ServeMI version, the importer and the model revision; `/metadata` returns the same as JSON. | T | 6, 11 |

### 3.4 Compliance

| Vision ID | MVP acceptance criteria | Verify | Feature |
|-----------|-------------------------|--------|---------|
| R-COMP-001 | Every template, and every file that is written into a package byte for byte (the REST app, the MLflow steps module), starts with `SPDX-License-Identifier: MIT-0`; a CI check fails on a copied file without it. | T | 6, 12, 26 |
| R-COMP-002 | The generated `pyproject.toml` (feature 6) and the deb copyright file (feature 10) carry `metadata.license` and no other licence. | I | 6, 10 |
| R-COMP-003 | The README's model card carries `metadata.authors`, `metadata.source` and the citation, if any. | I | 12 |

### 3.5 Design and Implementation

| Vision ID | MVP acceptance criteria | Verify | Feature |
|-----------|-------------------------|--------|---------|
| R-INST-001 | `uv tool install servemi-cli` gives the `servemi` CLI with the pure-Python importer; `servemi-import-mlflow`, `servemi-package-python`, `-deb`, `-rest`, `servemi-inference-runtime` and `servemi-archive` install separately; all share one version number. | D | 12, 42 |
| R-INST-002 | Each pure-Python reference package (the MLflow ones have development sources, which the archive refuses, design MVP-D-008) installs with `uv tool install "<pkg>[pinned]" --python <X.Y> --extra-index-url <archive>/simple` (the tested Python, design MVP-D-068) and then `<pkg> fetch`, and with `pip install --extra-index-url <archive>/simple <pkg>` into a project environment. A package with an accelerator index installs with the README's uv command, which adds `--index-strategy unsafe-best-match` (design MVP-D-066). | D | 8, 38, 40, 41 |
| R-BUILD-001 | A GitHub Actions workflow builds every distribution on a `v*` tag and publishes them to PyPI with trusted publishing. 0.1.0 alone is uploaded by hand from the tagged commit's build, to create the PyPI projects; the tagged run skips the files PyPI already holds (design MVP-D-070). | I | 12, 42 |
| R-BUILD-002 | `_servemi/` in each package holds `spec.yaml`, `package-config.yaml`, `pylock.toml` and both sidecars; `--version` reports the ServeMI version and the three hashes. | T | 6 |
| R-MAINT-001 | The end-to-end suite packages, tests and runs every reference model with every MVP packager in CI. | I | 12 |
| R-MAINT-002 | The docs cover the spec schema, the wire format, the generated CLI and API, config and every command, each with an example. | I | 12 |
| R-MAINT-003 | Every code block in the user documentation, `docs/guide/` (design MVP-D-024), is checked in CI by Sybil: `python` and `console` blocks run, with hidden setup blocks where needed, and `yaml` spec, config and wire examples are validated against their schema. | T | 12 |
| R-REUSE-001 | A test environment with only `servemi-spec` installed can load, validate, serialise and integrity-check a spec; `import servemi_spec` pulls in no other ServeMI distribution. | T | 2 |
| R-PORT-001 | MVP: Linux x86_64; the whole test suite, end-to-end included, runs and passes in CI on `ubuntu-24.04`. | T | 12 |
| R-PORT-002 | MVP: CI tests ServeMI on CPython 3.11, 3.12, 3.13, 3.14 and 3.15. A package's README states the tested combination; edge testing is P2. | T | 12 |
| R-COST-001 | CI uses GitHub Actions' free tier; the archive is local. No paid service is needed. | A | 12 |
| R-POC-001 | A demo script starts `serve --stdio` of a hand-written package in one uv environment and drives it from a client in another, for 1000 requests, then closes stdin and checks exit 0. The POC is kept in `poc/serve-session/`. | D | 1 |
| R-POC-002 | A hand-written spec for a small model generates, with a throwaway generator, a Python package whose code a reader can follow, which installs and runs its example. The POC is kept in `poc/codegen/`. Both POCs pass before feature 2 starts. | D | 1 |
| R-CM-001 | Distributions follow SemVer and share one version; the spec version is `"0"` while ServeMI is 0.x (R-FUNC-SPEC-003). | I | 12 |
| R-CM-003 | `CHANGELOG.md` exists, in Keep a Changelog form, with an entry per release. | I | 12 |

### 3.6 AI/ML

| Vision ID | MVP acceptance criteria | Verify | Feature |
|-----------|-------------------------|--------|---------|
| R-ML-001 | MVP: the README has a "Model card" section with the description, intended use (from `metadata.description`), licence, source and attribution. | I | 12 |

## 4. Verification

| Feature | Test suite | Status |
|---------|-----------|--------|
| 1 `mvp-poc` | `poc/serve-session/run.sh`, `poc/codegen/run.sh` (demonstrations) | passing |
| 2 `mvp-spec` | `distributions/servemi-spec/tests/` (valid and invalid spec corpus, round trips, JSON Schema subset, integrity) | passing |
| 3 `mvp-config` | `distributions/servemi/tests/levels/`, `distributions/servemi/tests/test_cli.py`, `distributions/servemi-spec/tests/test_levels.py` (precedence, merge rule, env, flags, errors) | passing |
| 4 `mvp-import` | `distributions/servemi/tests/import_/` (pure-Python shapes, workspaces, suggested config, sidecar) | passing |
| 5 `mvp-package` | `distributions/servemi/tests/package/`, `distributions/servemi-package-python/tests/` (stages, runs, lock reuse, config levels, generation, determinism, the wheel) | passing |
| 6 `mvp-runtime` | `distributions/servemi-package-python/tests/runtime/` (CLI, API, sessions, fetch, offline, exit codes, performance, SPDX headers) | passing |
| 7 `mvp-test` | `distributions/servemi/tests/package/test_package_test.py`, `distributions/servemi-package-python/tests/test_testing.py`, `tests/e2e/test_package_test.py` (the real install, `fetch` and `test`; needs `uv` and the package index) | passing |
| 8 `mvp-archive` | `distributions/servemi-archive/tests/`, `tests/e2e/test_archive.py` (real packages, `uv`, and the package index) | passing |
| 9 `mvp-mlflow` | `distributions/servemi-import-mlflow/tests/`, `tests/e2e/test_mlflow.py` (the reference models through import, package and test; needs `uv` and the package index) | passing |
| 10 `mvp-deb` | `distributions/servemi-package-deb/tests/`, `distributions/servemi-archive/tests/test_publish.py` (debs), `tests/e2e/test_deb.py` (a noble container with docker or podman, `uv` and the network) | passing |
| 11 `mvp-rest` | `distributions/servemi-package-rest/tests/` (session client, app over a stand-in session, tree), `tests/e2e/test_rest.py` (a noble container with docker or podman, `uv` and the network) | passing |
| 25 `mvp-lowest-pythons` | `test_lowest_bounds.py` on Python 3.11 to 3.15 (`SERVEMI_LOWEST_PYTHON`, a once-off run), the MLflow importer's tests | passing |
| 27 `mvp-example-paths` | `distributions/servemi/tests/import_/test_pipeline.py` (a relative example file is found beside the config, and a missing one names every directory searched) | passing |
| 28 `mvp-example-carry` | `distributions/servemi/tests/import_/test_pipeline.py` (two failed runs in a row each carry the example file found beside their config, and the last suggested config imports alone; a failed run carries no example file from the model directory) | passing |
| 29 `mvp-local-runtime` | `distributions/servemi/tests/package/test_local_wheels.py` (only ServeMI's own distributions need the wheels; an explicit `UV_FIND_LINKS` and an installation without a source tree add nothing; the wheels are built from the checkout once and reused; the lock passes them to uv with `--find-links`; changed sources change the `local_wheels` lock input, which the lock records and `--lock` reports as stale), `distributions/servemi-package-deb/tests/test_mounts.py` (the container mounts the directories of the local wheels a lock names) | passing |
| 30 `mvp-package-clarity` | `distributions/servemi-package-python/tests/runtime/` (`test_misc.py`: the CLI reaches `Model.predict`, an invalid request never reaches the model; `test_cli_python.py`: the `argparse` help lists every command and exit code, hides `--env.reject-unknown` but accepts it, config flags before or after the command and a repeated one failing, `--config` files before and after the command all read in order, an unknown option exits 2; `test_config.py`: a snake_case config flag exits 2, `Model(**fields)` reads nothing and `Config.from_env` does; `test_docstrings.py`: the model-card pointer on `Model` only, the plain `Parameters:` heading), `distributions/servemi-package-python/tests/test_generate.py` (the same names whatever the package name, every settable config field has its flag, the console script is `<pkg>.cli:main`, `_artifacts.json` lists each artifact's sources, the rendered files pass ruff) | passing |
| 31 `mvp-codec` | `distributions/servemi-package-python/tests/runtime/test_tensor.py` (safe casting widens, refuses what loses precision and refuses a bool array for a number, exact takes only arrays of the declared dtype, the JSON form is numpydantic's round-trip form and the Python API rejects it, a zero-dimension tensor), `tests/runtime/test_table.py` (a single item is one row, the row object is refused in Python, safe and exact column casting, a bool column is refused for a number), `tests/runtime/test_cli_python.py` (python-kind values are strict in Python and in JSON), `distributions/servemi-spec/tests/test_export.py` (the nested `value` form validates, a flat one doesn't), `tests/corpus/invalid.yaml` (`io-casting-unknown`, `example-tensor-value-*`), `distributions/servemi-package-python/tests/test_generate.py` (inline `Tensor(…, casting="safe")` annotations) | passing |
| 32 `mvp-config-names` | `distributions/servemi/tests/levels/test_config.py` and `distributions/servemi-package-python/tests/runtime/test_config.py` (the ServeMI and package config under their new names), `distributions/servemi/tests/test_cli.py` (`--help` says "config"), `tests/e2e/` (the generated `_config.py`), `scripts/gen_docs.py --check` (the `config.md` page) | passing |
| 33 `mvp-package-prefix` | `distributions/servemi-package-python/tests/test_generate.py` (the module, wheel, script, `PACKAGE` and README commands carry the prefix), `distributions/servemi-package-python/tests/runtime/` (the package's cache and config directories, `--version`, the ready frame), `distributions/servemi-package-deb/tests/test_tree.py` and `distributions/servemi-package-rest/tests/` (the deb names, `/opt`, `/usr/bin`, the REST command), `distributions/servemi/tests/` (the default `install_root`; `SERVEMI` is no `env_prefix`), `tests/e2e/` (installing and removing the debs, `uv tool install` of the archive's wheel) | passing |
| 34 `mvp-command-names` | `distributions/servemi/tests/package/test_package_test.py` (`--help` lists the words and the tools, a missing or unknown packager fails, `run_tool` runs a command under its own name, in its `--help` and error lines), `distributions/servemi/tests/package/` and `tests/e2e/` (every `package` and `import-and-package` call names the packager as a word) | passing |
| 35 `mvp-help-config` | `distributions/servemi/tests/test_cli.py` (each command's `--help` lists exactly its fields, every field names its commands, an unlisted field is still accepted) | passing |
| 36 `mvp-venv-detect` | `distributions/servemi/tests/import_/test_python_shapes.py` (`.venv` before `venv`, written as an extracted `importer.venv`, a named venv wins, a directory without `pyvenv.cfg` is none) | passing |
| 37 `mvp-suggested-templates` | `distributions/servemi/tests/import_/test_python_shapes.py` (the suggested config of a failed import shows the templates as commented lines marked `# template`, a short shape gets its long form, a placeholder is no valid name) | passing |
| 38 `mvp-accel-index` | `distributions/servemi/tests/package/test_lock.py` (the resolved `pyproject.toml` pins only the index table's packages to an explicit accelerator index), `distributions/servemi-package-python/tests/test_generate.py` (the uv command's `--index-strategy unsafe-best-match`, only with an index), `tests/e2e/test_accelerator_index.py` (a local HTTPS index with a dummy `torch` and an old `packaging`: the lock's sources, and the README's uv command with and without the flag) | passing |
| 39 `mvp-mlflow3` | `distributions/servemi-import-mlflow/tests/test_import.py` (a fake server with both layouts: a run's logged model, `models:/m-<id>`, registered versions whose source is a logged model or MLflow 2's artifact URI, the refusals), `tests/e2e/test_mlflow_server.py` (a real MLflow 3.18 server with an MLflow 3 and an MLflow 2 client; needs `uv` and the network, like the other e2e suites) | passing |
| 40 `mvp-install-python` | `distributions/servemi-package-python/tests/test_generate.py` (the uv command's `--python <target>` and the sentence saying why), `tests/e2e/test_archive.py` and `tests/e2e/test_accelerator_index.py` (installing with the README's `--python`) | passing |
| 41 `mvp-table-example-row` | `distributions/servemi-inference-runtime/tests/test_example_files.py`, `tests/e2e/test_mlflow.py` (a one-row CSV example for the sklearn reference model) | passing |
| 42 `mvp-pypi` | `distributions/servemi-package-python/tests/runtime/test_artifacts.py` (flags are never abbreviated; `fetch --artifact` passes on Python 3.11 and 3.12 in CI), `distributions/servemi/tests/import_/test_pipeline.py` (the install hint names `servemi-cli`), `ci.yml`'s `determinism` and `offline` jobs (both run locally; on GitHub they are inspected after the merge into `main`) | passing |
| 26 `mvp-inference-runtime` | `distributions/servemi-package-python/tests/` (the layout holds no runtime file, the one runtime requirement, the typed wrapper, the lowest-bounds tests with the runtime's own requirements at their lowest), `distributions/servemi-inference-runtime/tests/`, `tests/e2e/` (`UV_FIND_LINKS` to the two wheels) | passing |
| 24 `mvp-open-ranges` | `test_generate.py` (`test_pyproject`, the table model's dependencies), `tests/runtime/test_lowest_bounds.py`, `servemi-package-rest/tests/test_tree.py` | passing |
| 23 `mvp-lean-dependencies` | `distributions/servemi-package-python/tests/test_generate.py` (the schema and pyproject tests) | passing |
| 22 `mvp-io-descriptions` | `distributions/servemi/tests/import_/test_python_shapes.py` (an undescribed output is `description: null` and warned about; a described input is not), the importers' IO tests | passing |
| 21 `mvp-suggested-alignment` | `distributions/servemi/tests/import_/test_pipeline.py` (every commented line has its `#` in column 0, and deleting `# ` from a nested line pins it) | passing |
| 20 `mvp-venv` | `distributions/servemi/tests/import_/test_python_shapes.py` (a venv suggests the Python range and only the imported packages, local versions off; a path that isn't a venv fails naming the setting) | passing |
| 19 `mvp-authors-suggestion` | `distributions/servemi/tests/import_/test_pipeline.py` (the missing-fields test: the suggested config holds `authors` as a list) | passing |
| 18 `mvp-example-suggestion` | `distributions/servemi/tests/import_/test_python_shapes.py` (a complete IO without examples suggests one with its files in the failed workspace; passing it back copies the file and records a relative path; an absolute path outside the specs directory is refused; a several-dimension string shape is read), `test_pipeline.py` (the failed workspace's `examples/`) | passing |
| 17 `mvp-artifact-suggestion` | `distributions/servemi/tests/import_/test_python_shapes.py` (a relative `Path` default, bare or in `Field`, is suggested with its checksum and size; a path outside the model directory isn't) | passing |
| 16 `mvp-init-signature` | `distributions/servemi/tests/import_/test_python_shapes.py` (artifacts in the spec with an `__init__` without `artifact_paths` fail naming the signature) | passing |
| 15 `mvp-shape-literals` | `distributions/servemi/tests/import_/test_python_shapes.py` (the literal shape form, and `int` as a free dimension) | passing |
| 14 `mvp-scalar-tensor` | `distributions/servemi-package-python/tests/test_generate.py` (a scalar tensor's schema), `tests/runtime/test_tensor.py` (a number is a zero-dimension tensor) | passing |
| 13 `mvp-mlflow-config` | `distributions/servemi-import-mlflow/tests/test_import.py` | passing |
| 12 `mvp-release` | `distributions/servemi-package-python/tests/runtime/test_docstrings.py`, `distributions/servemi/tests/test_release.py`, `docs/guide/` (Sybil), `.github/workflows/` | passing (the workflows run on GitHub only) |

Each feature adds the per-requirement rows to the table below as its tests land: requirement ID, test, status. The tests of feature 2 are in `distributions/servemi-spec/tests/`.

| Requirement | Test | Status |
|-------------|------|--------|
| R-FUNC-SPEC-001 | `test_yamlconf.py` (strict loader), `test_spec_valid.py` (YAML and JSON round trips, `.json` rejected) | passing |
| R-FUNC-SPEC-002 | `test_spec_invalid.py` (147 invalid specs, each naming its field), `test_spec_valid.py` (every valid spec passes); "no packager defines a default" inspected on 2026-12-03: no `servemi-package-*` module gives a spec field a value the spec doesn't hold (the deb and REST copyright files fall back to the package name for authors, which a valid spec, with at least one author, never reaches) | passing |
| R-FUNC-SPEC-003 | `test_spec_invalid.py` (`spec-version-*`), `test_partial_and_errors.py` | passing |
| R-FUNC-SPEC-004, -005, -006 | `test_spec_invalid.py` (`input-name-*`, `input-kind-*`, `parameter-*`, `python-nested-tensor`), `test_rules.py` (an input and a parameter may share a name); the conformance test across interfaces is in feature 6 | passing (part) |
| R-FUNC-SPEC-007 | `test_export.py` (the batch form of every kind); the generated pipeline's loops are in feature 6 | passing (part) |
| R-FUNC-SPEC-008, R-INT-010 | `test_spec_invalid.py` (`python-*`, `dependency-*`, `index-*`, `device-*`, `system-*`), `test_rules.py` | passing |
| R-FUNC-SPEC-009 | `test_spec_invalid.py` (`artifact-*`, `bundled-*`, `group-*`), `test_integrity.py` (bundled files, the caps), `test_rules.py` (development sources) | passing |
| R-FUNC-SPEC-010 | `test_spec_invalid.py` (`code-*`), `import_/test_pipeline.py` (`artifact_paths` names against the artifacts: a missing one is a gap, an extra one fails naming it) | passing |
| R-FUNC-SPEC-011, -020 | `test_spec_invalid.py` (`metadata-*`, `environment-name-*`, `description-too-long`), `test_rules.py`; `test_python_shapes.py` (an undescribed output is `null`, logged as a default and warned about) | passing |
| R-FUNC-SPEC-012 | `test_spec_invalid.py` (`example-*`), `test_integrity.py` (an example file over the cap), `import_/test_pipeline.py` (an example file over the cap fails import with the hint; checksums filled in, and a stated one that disagrees fails), `servemi-inference-runtime/tests/test_example_files.py` (a table file is its one row; more rows fail naming the count), `tests/e2e/test_mlflow.py` (the sklearn reference model passes with a one-row CSV example) | passing |
| R-FUNC-SPEC-014, -015 | `test_spec_invalid.py` (`tensor-*`, `table-*`, `example-tensor-*`, `example-table-*`); bounds at request time are in feature 6 | passing (part) |
| R-FUNC-SPEC-016 | `test_pykind.py` (every keyword outside the list is rejected; the round trip of every python-kind schema in the corpus and of each form) | passing |
| R-FUNC-SPEC-017 | `test_export.py` (draft 2020-12 validity, the reference examples validate with `jsonschema`, the bad documents don't, `jsonvalid` agrees with `jsonschema`) | passing |
| R-FUNC-SPEC-018 | `test_spec_invalid.py` (`example-bytes-*`); `--input-file` is in feature 6 | passing (part) |
| R-FUNC-SPEC-019 | `test_integrity.py` (comments and indentation pass; a changed value, an added, removed or edited code file fails naming it) | passing |
| R-REUSE-001 | `test_reuse.py` (no other ServeMI module imported, no other ServeMI distribution required, end-to-end use of the public API) | passing |

The tests of feature 3 are in `distributions/servemi/tests/` and, for the level loader, `distributions/servemi-spec/tests/test_levels.py`.

| Requirement | Test | Status |
|-------------|------|--------|
| R-FUNC-CFG-001 | `levels/test_config.py` (the reference, `python -m servemi.config`, lists every ServeMI and importer setting); the generated packages' config module is feature 6, the docs page feature 12 | passing (part) |
| R-FUNC-CFG-002 | `levels/test_config.py` (each level over the one below, XDG variables, nested names), `levels/test_package_config.py` (prefix derivation, bad prefixes); the generated package's side is in feature 6 | passing (part) |
| R-FUNC-CFG-003 | `levels/test_documents.py` (a field of each other scope in the spec, the package config and ServeMI's config, each naming the right scope), `test_cli.py` (a flag of another scope); runtime config (`install_root` in it) is in feature 6 | passing (part) |
| R-FUNC-CFG-005 | `levels/test_package_config.py` (`target.python` inside the spec's range, no package-config path is a spec path over the three configs) | passing |
| R-FUNC-CFG-008 | `levels/test_config.py`, `test_cli.py` (unknown `SERVEMI__X`, `SERVEMI__SPEC__X`, `SERVEMI__PACKAGE__X`; `env.reject_unknown: false` from the environment or a file); generated packages are in feature 6 | passing (part) |
| R-FUNC-IMP-010 | `test_levels.py` (leaf merge, lists whole, `!replace`, indexes, overlaps within a level), `levels/test_documents.py` (the six import levels in order), `import_/test_pipeline.py` (the user-defaults file is the level above the field defaults and below extracted values, and holds spec fields only) | passing |
| R-FUNC-IMP-011 | `levels/test_documents.py` (two incomplete files merge into a valid spec; every error at once) | passing |
| R-FUNC-IMP-012 | `levels/test_documents.py` (`SERVEMI__SPEC__METADATA__VERSION=1.10` is the string `"1.10"`, typed and nullable fields), `test_levels.py` (variables to paths), `import_/test_pipeline.py` (the `env:` line import prints, a file beats the environment) | passing |
| R-INT-002 | `test_cli.py` (`-i` without and with a terminal writes nothing and exits 2; stdin closed) | passing |
| R-INT-004 | `servemi-spec/tests/test_partial_and_errors.py` (a spec), `levels/test_package_config.py` (a package config: a value outside its allowed set stands for out of range, as a package config has no numeric bounds), `levels/test_config.py` (a ServeMI setting: no missing field, as every setting has a default): a wrong type, a missing field, an unknown field, an out-of-range value | passing |
| R-FUNC-PKG-004 | `levels/test_package_config.py` (each config extends the one below: written early, as feature 3 defines the three schemas, MVP-D-029); `servemi/tests/package/test_config_models.py` (the fields of each config are accepted by the one above); `servemi-package-deb/tests/test_tree.py` (the deb packager is a subclass of the Python packager and uses its config model); `servemi-package-rest/tests/test_tree.py` (the REST packager is a subclass of the deb packager, and its deb depends on the model deb) | passing |
| R-FUNC-PKG-001 | `package/test_package_run.py` (a missing spec, a changed spec naming its checksum, changed code naming the file, an incomplete workspace pointing to the suggested config), `package/test_package_config.py` (a hand-edited or malformed integrity block, missing fields listed together; exit 2) | passing |
| R-FUNC-PKG-003 | `servemi-package-python/tests/test_generate.py` (two generations of each corpus spec are byte-identical, and `source_hash` leaves out the sidecars and `build.json`), `test_package.py` (the wheel is reproducible); the two-runner comparison is the `determinism` jobs of `.github/workflows/ci.yml` (`scripts/ci_checks.py digest`) | passing (the comparison runs on GitHub only) |
| R-FUNC-PKG-015 | `package/test_lock.py` (the `[tool.servemi]` table and its hash over the canonical JSON, reuse with the resolver patched to fail, a changed input, `--lock` matching and stale naming the input, a hand-edited table; the resolved `pyproject.toml` pins only the index table's packages to an explicit accelerator index), `tests/e2e/test_accelerator_index.py` (a dummy `torch` and an old `packaging` on a local HTTPS index: the lock takes torch from it and packaging from PyPI) | passing |
| R-FUNC-PKG-020 | `package/test_package_run.py` (run layout, `latest`, the sidecar, retention of failed runs, a successful run never pruned), `package/test_package_config.py` (the sidecar's `meta`) | passing |
| R-FUNC-CFG-004 | `package/test_package_config.py` (the three files are written; a written config is accepted again and a hand edit is refused; an invalid value writes the suggested config only; the missing fields are listed together); `servemi package test` and `servemi-archive publish` refusing an edited file are in features 7 and 8 | passing (part) |
| R-FUNC-CFG-006 | `package/test_package_config.py` (the deb variable sets its field, precedence of environment, files and flags, a foreign variable is ignored, a flag for another packager's field is refused naming it) | passing |
| R-INT-005 | `test_cli.py` (field flags work and are absent from `--help`, kebab-case to snake_case, snake_case refused naming the kebab form); the page is `docs/guide/reference/flags.md` | passing |

The tests of feature 4 are in `distributions/servemi/tests/import_/` (`test_pipeline.py`, `test_python_shapes.py`, `test_workspaces.py`).

| Requirement | Test | Status |
|-------------|------|--------|
| R-INT-001 | `test_pipeline.py` (`--help` lists `import` and `spec validate`; `migrate` is absent), `package/test_package_test.py` (`--help` lists the five commands); `package` is tested in `package/test_package_run.py`; `package test` and `import-and-package` in `tests/e2e/test_package_test.py` | passing |
| R-FUNC-IMP-001 | `test_pipeline.py` (`servemi import python`, an unknown source, `mlflow` without its distribution, with the install hints), `servemi-import-mlflow/tests/test_import.py` (the `mlflow` source: a directory, `runs:/`, `models:/`, in MLflow 2's and 3's layouts) | passing |
| R-FUNC-IMP-002 | `test_pipeline.py` (a re-import that changes an artifact prints its old and new checksum and continues), `servemi-import-mlflow/tests/test_import.py` (files downloaded from a tracking server are in the cache by sha256; the spec's checksums equal those of the same files as a directory) | passing |
| R-FUNC-IMP-003 | `test_pipeline.py` (`*.py` and `py.typed` copied with their layout, a warning per skipped file, the steps module, a module that raises on import is never imported), `test_python_shapes.py` (the steps module of each shape) | passing |
| R-FUNC-IMP-004 | `test_python_shapes.py` (a type alias, a re-exported class, an inherited field and a module-level constant as a bound; a signature and an example that disagree), `test_pipeline.py` (the same, naming both) | passing |
| R-FUNC-IMP-005 | `test_pipeline.py` (each default logged as `default: <path> = <value> (<reason>)` and explicit in the spec; the index default) | passing |
| R-FUNC-IMP-006 | `test_pipeline.py` (gaps exit 2 in one error with the incomplete suggested config; without `metadata.name` nothing is written; filling a gap completes the import) | passing |
| R-FUNC-IMP-007 | `test_pipeline.py` (header, live flag values, `# config:` lines, origin markers, empty missing fields, suggestions beside them, the `importer:` section, a mapping whose leaves are all commented is commented too; passing it back reproduces `integrity.spec` and `integrity.code`; uncommenting an extracted line overrides it) | passing |
| R-FUNC-IMP-009 | `test_pipeline.py` (every `meta` field, importer config, `generated_at` kept for an identical spec, the git revision) | passing |
| R-FUNC-IMP-013 | `test_pipeline.py` (the header line; `spec validate` exits 0 for a valid spec and 2 for a mismatched or missing integrity block, naming the spec checksum or each changed code file); `servemi package` rejecting the same specs is in feature 5 | passing (part) |
| R-FUNC-IMP-014 | `test_workspaces.py` (names, `-N` suffixes, relative `latest`, `.gitignore`, pruning), `test_pipeline.py` (a failed workspace holds the sidecar, the suggested config and, for a suggested example, its files; one carries the example files found beside a config and no file from the model directory; pruning through the command) | passing |
| R-FUNC-IMP-019 | `test_python_shapes.py` (named arguments, an `inputs` class, a pydantic return, one annotated value, a `dict` with names from examples; tensor, table and python kinds; a `dict` parameters annotation, a custom validator, a type outside the subset and an arbitrary class are rejected; unreadable annotations are gaps a config file fills; `extract_io: false` with `return_form`) | passing |
| R-SEC-002 | `test_pipeline.py` (import and `spec validate` with a code module that raises on import); the page is `docs/guide/security.md` | passing |

The tests of feature 6 are in `distributions/servemi-package-python/tests/runtime/` (each builds a package from a spec, then runs it as a subprocess): `test_cli_python.py`, `test_bytes.py`, `test_tensor.py`, `test_table.py`, `test_artifacts.py`, `test_serve.py`, `test_config.py`, `test_misc.py`, `test_schema_equality.py` and `test_spdx.py`.

| Requirement | Test | Status |
|-------------|------|--------|
| R-INT-020, R-INT-021 | `test_cli_python.py` (one JSON document on stdout while the model prints; exit codes 0, 1 for an unexpected failure, 2, 3 and 4 for a missing dependency; `--help` lists the codes), `test_artifacts.py` and `test_config.py` (4); the README's exit codes are rendered from its template | passing |
| R-INT-022 | `test_config.py` (the constructor reads no environment; `from_env` of `Model` and of `Config` does; the generated classes only; assignments to the config fields are validated); `test_generate.py` (the same names whatever the package name) | passing |
| R-INT-023, R-FUNC-INF-002 | `test_serve.py` (ready frame, 1000 mixed requests in order, pipelined requests, error frames, malformed and unknown frames, four concurrent sessions, parent killed, noisy stderr) | passing (part: the wire-format page is feature 12) |
| R-FUNC-CFG-002, R-FUNC-CFG-003, R-INT-010, R-INT-011 | `test_config.py` (each level overrides the one below, later files win, flags in kebab-case, the device setting, snake_case flags refused with the kebab spelling) | passing |
| R-FUNC-CFG-008, R-OBS-001 | `test_config.py` (an unknown variable fails naming it, `env.reject_unknown=false` warns, a field of another scope names the scope, JSON logs on stderr) | passing |
| R-FUNC-SPEC-007 | `test_tensor.py`, `test_table.py`, `test_cli_python.py` (loop for a model that is not batched, a batch of one for one that is, batch sizes that differ) | passing |
| R-FUNC-SPEC-014, R-FUNC-SPEC-015 | `test_tensor.py` (dimension bounds, rank, dtype, how `value` nests (a flat `data` until feature 31), non-finite numbers, unknown keys), `test_table.py` (missing and extra columns, cell checks with row and column, nulls) | passing |
| R-FUNC-SPEC-023 | `test_tensor.py` (safe casting widens and refuses what loses precision; exact takes only arrays of the declared dtype), `test_table.py` (columns cast the same way; a bool is never a number), `test_export.py` and `tests/corpus/invalid.yaml` (`io-casting-unknown`) | passing |
| R-FUNC-SPEC-018 | `test_bytes.py` (base64 in and out, invalid base64 names the field, `--input-file` reads a file's bytes, its errors exit 2) | passing |
| R-FUNC-INF-007, R-FUNC-INF-008, R-FUNC-INF-011, R-FUNC-INF-014, R-SEC-001, R-REL-003 | `test_artifacts.py` (missing artifact exits 4 naming it and `fetch`, verification, a flipped byte in a downloaded or bundled file, a second fetch changes nothing, mirrors and the fallback log, every source listed on failure, `--artifact` replacements, no network after `fetch`, tested with unreachable proxies rather than a network namespace, unsupported schemes) | passing (the network namespace run is the `offline` job of `ci.yml`, `scripts/ci_checks.py offline`, on GitHub only) |
| R-OBS-002 | `test_cli_python.py` (`--version`), `servemi-package-rest/tests/test_app.py` and `tests/e2e/test_rest.py` (`/metadata`) | passing |
| R-PERF-001 | `test_serve.py` (500 requests after 20 warm-ups: the median added latency of a session request is at most 50 ms) | passing |
| R-FUNC-PKG-002, R-FUNC-PKG-012, R-FUNC-PKG-013 | `distributions/servemi-package-python/tests/test_generate.py` (`ruff check` and `ruff format --check` over every rendered file), `test_cli_python.py` (the package runs with every `servemi*` module blocked but the runtime and `servemi-spec`; `pytest --pyargs <mod>.tests` runs the generated example tests; `<pkg> test`); the clean-environment install is in the feature 7 table | passing |
| R-FUNC-INF-013 | `test_cli_python.py` (CUDA builds warn, naming the package and the CPU index command; CPU builds don't; `fetch` and the constructor each warn once with a CUDA torch installed) | passing |
| R-REL-002 | `test_artifacts.py` (missing and corrupted artifacts), `test_cli_python.py` (a missing dependency) | passing |
| R-FUNC-SPEC-016, R-FUNC-SPEC-017 (the adapters' part) | `test_schema_equality.py` (each tensor and table adapter's schema equals `servemi_spec.export_json_schema`, single and batch) | passing |
| R-COMP-001 | `test_spdx.py` and `scripts/check_spdx.py` (the CI job is feature 12's) | passing |
| R-FUNC-INF-001, R-FUNC-INF-005 | `test_cli_python.py`, `test_tensor.py`, `test_table.py`, `test_bytes.py` (single and batch calls through the CLI, the Python API and sessions, and `<pkg> test` runs the examples), `servemi-package-rest/tests/test_app.py` (single and batch through REST) and `tests/e2e/test_rest.py` (REST and the CLI give the same answer) | passing |
| R-FUNC-INF-004 | `test_misc.py` (an invalid request never reaches the model), `test_cli_python.py` (exit 2 naming the field), `test_serve.py` (an error frame), `servemi-package-rest/tests/test_app.py` (422 naming the field, the model never called) | passing |
| R-FUNC-PKG-009, R-INT-024, R-SEC-003 | `servemi-package-rest/tests/test_app.py` (routes, 503 while loading, requests one at a time, OpenAPI schemas equal the models' exported JSON Schemas, loopback default), `test_tree.py` (own lock without the model's dependencies, `Depends` on the model deb at its version, the unit installed and not enabled, no-authentication notice), `tests/e2e/test_rest.py` | passing |
| R-REL-001, R-REL-004 | `servemi-package-rest/tests/test_session.py` (a model that dies mid-request gives "serve session exited (code 7)", a new session starts, 10 MB on stderr, a session that cannot load), `test_app.py` (503 and the next request starts a new session) | passing |
| R-INT-023 | `tests/e2e/test_rest.py` (the same answer from the command line and REST, and 422 for an invalid request) | passing (part: the wire-format page is feature 12) |
| R-FUNC-INF-006 | `test_misc.py` (`codec` accepts `json` only, the frames carry `application/json`) | passing |
| R-FUNC-INF-009 | `test_cli_python.py` (`PASS` lines), `test_misc.py` (`FAIL` with expected and actual values and a `# suggested` snippet) | passing |
| R-FUNC-INF-010 | `test_misc.py` (the CLI reaches the wrapper's `predict`); every value-setting option is a config field (inspection of the package's `cli.py`, MVP-D-055) | passing |
| R-BUILD-002 | `test_misc.py` (`_servemi/` holds the spec, package config and sidecars; `--version` reports the hashes) | passing |
| R-COMP-002 | `distributions/servemi-package-python/tests/test_generate.py` (`pyproject.toml` carries `metadata.license`), `distributions/servemi-package-deb/tests/test_tree.py` (the copyright file carries the licence and no other) | passing |

The tests of feature 7 are in `distributions/servemi/tests/package/test_package_test.py` (the command around a packager's test, with a fake packager), `distributions/servemi-package-python/tests/test_testing.py` and `tests/e2e/test_package_test.py` (the real commands).

| Requirement | Test | Status |
|-------------|------|--------|
| R-FUNC-PKG-016 | `tests/e2e/test_package_test.py` (a new environment from the lock and the wheel, `fetch` and `test`, `test-result.yaml` with the hash, status, reason, environment and examples; a failing example gives `failed` and exit 3; a file the packager can't test gives `not-tested` and exit 4; a deb with no container runtime gives `not-tested` with that reason (`distributions/servemi-package-deb/tests/test_tree.py`) a deb in a noble container passes (`tests/e2e/test_deb.py`), and so do a model deb and a REST deb with the examples sent over HTTP (`tests/e2e/test_rest.py`); a new test replaces the entry for the same file; an edited package config is refused with exit 2), `package/test_package_test.py` (exit codes 0, 3, 4 and never 0 for `not-tested`; other files' results are kept; the cache directory is passed) | passing |
| R-FUNC-PKG-007 | `tests/e2e/test_deb.py` (a noble container installs the deb with `SERVEMI_DEB_WHEELS`: `/opt/<pkg>` holds the interpreter and the lock, `/etc/<pkg>/config.yaml` is written, `<pkg>` is on `PATH` and predicts; `dpkg-reconfigure` succeeds and keeps an edited config; `apt remove` deletes `/opt/<pkg>` and the link and keeps `/etc/<pkg>`; `apt purge` leaves nothing), `distributions/servemi-package-deb/tests/test_tree.py` (the tree, the scripts' syntax, the Debian version of a pre-release, a configured install root, both package sources, a reproducible build) | passing |
| R-FUNC-PKG-017 | `tests/e2e/test_deb.py` (`EXTERNALLY-MANAGED` is in the interpreter's stdlib directory and installing into it is refused with the message pointing to the Python package), `test_tree.py` (the control description states the supported interfaces) | passing |
| R-FUNC-PKG-018 | `tests/e2e/test_package_test.py` (the spec, the run's source, config and lock and the test result of `import-and-package` equal those of the three commands one after another, apart from timestamps and sidecars) | passing |
| R-FUNC-PKG-002 | `tests/e2e/test_package_test.py` (the package passes `test` in an environment made from the lock and the wheel alone, and the lock's only `servemi` distributions are the runtime and `servemi-spec`) | passing |

The tests of feature 8 are in `distributions/servemi-archive/tests/` (publishing with a fake download) and `tests/e2e/test_archive.py` (real packages).

| Requirement | Test | Status |
|-------------|------|--------|
| R-FUNC-REPO-005 | `test_publish.py` (PEP 503 pages with `#sha256=` and `data-requires-python`; a wheel with no result, a failed or not-tested one, one changed after its test, one whose package config was edited, and one with a development source are refused and nothing is written; one bad wheel in a list publishes none; `serve` writes a read-only compose file with dotfiles denied), `test_cli.py` (exit codes and messages), `tests/e2e/test_archive.py` (an untested package is not published), and for debs `test_publish.py` (the deb enters `apt/` with `Packages`, `Packages.gz` and `Release`; a deb with no result, a not-tested one, one changed after its test, one whose run has no wheel, and one whose artifacts have development sources are refused and nothing is written) and `tests/e2e/test_deb.py` (a noble container installs the published deb from `deb [trusted=yes] file:/archive/apt ./`) | passing |
| R-FUNC-REPO-006 | `test_publish.py` (each upstream artifact is copied once, a second package sharing it adds nothing and downloads nothing, the checksum is verified first, ServeMI's cache is used before the network, an unreachable or wrong upstream fails before any write), `tests/e2e/test_archive.py` (a package whose upstream host is unreachable fetches from the mirror) | passing |
| R-INST-002 | `tests/e2e/test_archive.py` (`uv tool install "sized[pinned]" --python <the README's> --extra-index-url <archive>/simple`, then `sized fetch`; and `uv pip install` into a project environment). The MLflow reference packages are refused by the archive (MVP-D-008) and need no install test; `tests/e2e/test_accelerator_index.py` (the README's uv command for a package with an accelerator index) | passing |

The tests of feature 9 are in `distributions/servemi-import-mlflow/tests/` (`test_signature.py`, `test_import.py` with a fake tracking server on loopback, `test_steps.py`) and `tests/e2e/test_mlflow.py` (the reference models in `tests/reference/mlflow/`).

| Requirement | Test | Status |
|-------------|------|--------|
| R-FUNC-IMP-020 | `test_signature.py` (named and unnamed TensorSpec, named ColSpec as a table, unnamed single-column ColSpec as a python list, `params`, free dimensions as gaps with suggestions, and every unsupported case as an error naming the field), `test_steps.py` (each output form is converted for each kind of output; a pinned form that doesn't match fails naming both; an unknown form is logged once per process), `test_import.py` (a model directory, `runs:/` and `models:/` against a tracking server; a model without a signature and the config that fills it, or fails naming `io.inputs`), `tests/e2e/test_mlflow.py` (both reference models pass their examples in a package; a wrong pinned form fails the example; the archive refuses a package whose sources are local files), `tests/e2e/test_mlflow_server.py` (a real MLflow 3.18 server: the reference model logged by an MLflow 3 and an MLflow 2 client imports by run, by registered version and by logged-model id, every recorded URL gives its checksum, and the logged model packages and passes) | passing |

The tests of feature 12 are in `distributions/servemi-package-python/tests/` (`runtime/test_docstrings.py`, `test_generate.py`, `runtime/test_misc.py`), `distributions/servemi/tests/test_release.py` and `docs/guide/` (Sybil: `python -m pytest docs/guide`). The CI workflows (`.github/workflows/ci.yml`, `release.yml`) run on GitHub and are inspected, not run here.

| Requirement | Test | Status |
|-------------|------|--------|
| R-INT-026 | `runtime/test_docstrings.py` (`inspect.getdoc` of `Model`, `predict`, `predict_batch`, `from_env`, `Inputs`, `InputsBatch`, `Params`, `Outputs` and `OutputsBatch` of the reference models: description, the model-card pointer on `Model` only, kind, type, shape, bounds, defaults, field descriptions, batching note, call example; the call examples run as doctests against the tensor and table models) | passing |
| R-FUNC-PKG-005 | `test_generate.py` (`[pinned]` entries carry `python_full_version >= "<the lock's Python>" and python_full_version < "<its next minor>"`, no URLs or local versions; the README's two install commands (`pip install` for the library, `uv tool install '<pkg>[pinned]'` for the executable), the index when `environment.index` is set, with `--index-strategy unsafe-best-match` on the uv command only, the uv command's `--python <target>`, the tested combination), `tests/e2e/test_archive.py` (both install paths of the published package), `tests/e2e/test_accelerator_index.py` (the README's uv command with an accelerator index installs and passes `test`, and fails without the flag) | passing |
| R-ML-001, R-COMP-003 | `test_generate.py` (the README's "Model card" with description and intended use, licence, authors, source and citation) | passing |
| MVP-OPEN-004 | `runtime/test_misc.py` (a pickle that names a user class by its original module loads, and the alias is gone afterwards) | passing |
| R-INT-023 | `docs/guide/reference/wire-format.md` (every example is validated against the schema exported for the spec on the page, and the error document), with the conformance tests of features 6 and 11 | passing |
| R-FUNC-CFG-001 | `test_release.py` (`docs/guide/reference/config.md` equals what `scripts/gen_docs.py` generates from the config modules, except the REST server's three config, listed in the script and checked by the REST tests (design MVP-D-038); CI also runs `gen_docs.py --check`) | passing |
| R-MAINT-002, R-MAINT-003 | `docs/guide/` under Sybil: python blocks run, console blocks run their commands in a scratch directory and compare the output, `{.yaml .spec}` blocks are validated as specs, `{.json .wire-*}` blocks against the exported JSON Schema; `mkdocs build --strict` builds the site | passing |
| R-CM-001, R-CM-003, R-INST-001 | `test_release.py` (one version, siblings pinned with `==`, a tag matches the version and has a `CHANGELOG.md` entry); `CHANGELOG.md` | passing |
| R-BUILD-001, R-MAINT-001, R-PORT-001, R-PORT-002, R-COST-001 | `.github/workflows/ci.yml` (ubuntu-24.04, CPython 3.11 to 3.15, checks, unit, e2e and docs, plus the `determinism` and `offline` jobs of R-FUNC-PKG-003 and R-REL-003) and `release.yml` (a `v*` tag builds every distribution and publishes with trusted publishing) | inspected (runs on GitHub) |
| R-COMP-001 | `scripts/check_spdx.py` runs in `ci.yml` | passing |

## 5. Appendixes

### Appendix A: Open Questions

| ID | Question | Affects |
|----|----------|---------|
| ~~MVP-OPEN-001~~ | Resolved by design MVP-D-019: install from `pylock.toml` only, with no `requirements.txt` fallback. | R-FUNC-PKG-015, R-FUNC-PKG-016, R-FUNC-PKG-007 |
| ~~MVP-OPEN-002~~ | Resolved by design MVP-D-015: tables use Pandera, with no fallback. | R-FUNC-SPEC-015, R-FUNC-IMP-019 |
| ~~MVP-OPEN-003~~ | Resolved by design MVP-D-027: the 50 ms test runs as written, with no CI-specific margin. | R-PERF-001 |
| ~~MVP-OPEN-004~~ | Resolved by design MVP-D-038: the user's top-level module names are aliased in `sys.modules` while `load` runs. Was: copied user code is imported as `<mod>._model.<module>` (design MVP-D-017), so a pickle that names a user class by its original module (`knn.features.Scaler`) doesn't load. Options: document it; alias the user's top-level names in `sys.modules` while `load` runs; reject pickled artifacts whose class references are user modules (read with `pickletools`, without loading). | R-FUNC-PKG-013, R-FUNC-IMP-019 |
