# Software Requirements Specification
## For ServeMI — Vision

Version 0.21  
Prepared by Jason Jooste  
Personal open-source project  
2026-12-07

> **Status:** Vision baseline. Only deliberately deferred questions remain open; they are marked `❓ OPEN-nnn` and listed in [Appendix A](#appendix-a-open-questions). The reasoning behind decisions is in the design decisions of [vision_design.md](vision_design.md) (`D-nnn`). Requirements are in table form. Each phase's requirements document cites the ones it covers by ID and adds what the vision leaves out: acceptance criteria, exact limits, edge cases and verification.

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
    * [3.4 Compliance](#34-compliance-r-comp)
    * [3.5 Design and Implementation](#35-design-and-implementation)
    * [3.6 AI/ML](#36-aiml)
* [4. Verification](#4-verification)
* [5. Appendixes](#5-appendixes)
<!-- TOC -->

## Revision History

| Name | Date | Reason For Changes | Version |
|------|------|--------------------|---------|
| Jason Jooste | 2026-11-26 | Baseline. | 0.1 |
| Jason Jooste | 2026-11-26 | MVP phase: unreadable annotations are gaps, and an importer setting turns off reading them (R-FUNC-IMP-018, R-FUNC-IMP-019, D-019); loopback `http://` is a development source (R-FUNC-SPEC-009, R-FUNC-INF-014, D-049); the python-kind keyword list is completed by the MVP design (R-FUNC-SPEC-016); the spec version is `"0"` during ServeMI 0.x (R-FUNC-SPEC-003); R-MAINT-003 covers the user documentation. | 0.2 |
| Jason Jooste | 2026-11-27 | Revised in the MVP phase: R-INT-026 (the call example is on the callables, built from the first example without a file reference; the classes carry fields only, D-060). | 0.3 |
| Jason Jooste | 2026-11-28 | Revised in the MVP phase: R-FUNC-IMP-025 (a P3 warning for files opened by a path in `__init__`). | 0.4 |
| Jason Jooste | 2026-11-28 | Revised in the MVP phase: R-MAINT-005 (P3: the user documentation explains the environment's `index` field). | 0.5 |
| Jason Jooste | 2026-11-28 | Revised in the MVP phase: R-FUNC-IMP-026 (P3: one entry per key in the suggested config, and a review of how it is built). | 0.6 |
| Jason Jooste | 2026-11-28 | Revised in the MVP phase: R-FUNC-IMP-027 (P3: automatic detection of the model's virtual environment). | 0.7 |
| Jason Jooste | 2026-11-28 | Revised in the MVP phase: R-FUNC-SPEC-020 (an undescribed input or output is an explicit `null` and a warning); R-FUNC-SPEC-021 and R-FUNC-IMP-028 (P3: a comment on every spec entry, and hints for empty optional fields in the suggested config). | 0.8 |
| Jason Jooste | 2026-11-28 | Revised in the MVP phase: CON-4 and A2 (numpydantic is read by import, and generated packages don't depend on it; vision D-005, MVP-D-049). | 0.9 |
| Jason Jooste | 2026-11-28 | Revised in the MVP phase: R-FUNC-PKG-002 (a generated package depends on one ServeMI distribution, the inference runtime, instead of being standalone; vision D-003, MVP-D-050); R-COMP-001 (the MIT-0 files are the templates and the files written into a package, not a runtime library); R-REUSE-002 (the codecs are in the runtime). | 0.10 |
| Jason Jooste | 2026-12-01 | Added in the MVP phase, for P2: IO groups, named IO schemas with shared example requests, kept outside the specs (R-FUNC-SPEC-022, R-FUNC-IMP-029, OPEN-006, D-061). | 0.11 |
| Jason Jooste | 2026-12-01 | P2 starts with ServeMI's own Python index and hosted archive mirror (§2.6, OPEN-002 is answered first in P2; D-050). Revised in the MVP phase: R-FUNC-PKG-015 (a lock input for ServeMI's own distributions while they are built from a local source tree; D-035, MVP-D-053). | 0.12 |
| Jason Jooste | 2026-12-02 | Revised in the MVP phase: R-INT-022, R-INT-026, R-FUNC-INF-010, R-FUNC-PKG-002, R-FUNC-SPEC-011, R-FUNC-CFG-002 and R-FUNC-IMP-010 (a package's flags don't index list elements) and the vocabulary (every package exposes the same names, `Model`, `Config`, `Inputs`…; the package wrapper is a plain class whose steps are written out in the package, and the command line is `argparse` in the package; the model-card pointer is on the wrapper only; D-048, MVP-D-054–056); §2.4 (model consumers need no pydantic-settings knowledge, everyone else does). | 0.13 |
| Jason Jooste | 2026-12-02 | Added in the MVP phase: CON-10 and R-FUNC-SPEC-023 (the spec defines the runtime's behaviour: one `io.casting` rule, strict IO classes; D-062). Revised: R-INT-023 and the vocabulary (the wire format's values copy the libraries' JSON forms, and the Python API has no wire form; D-047, MVP-D-057). | 0.14 |
| Jason Jooste | 2026-12-03 | Revised in the MVP phase: R-FUNC-CFG-002, R-FUNC-CFG-008, R-FUNC-IMP-009 and the vocabulary ("config" for what was called "settings"; only pydantic-settings' own names keep the word; MVP-D-058). | 0.15 |
| Jason Jooste | 2026-12-03 | Revised in the MVP phase: R-FUNC-SPEC-011 and R-FUNC-REPO-004 (the distribution, import name, command and system paths of a package carry the prefix `servemi-model-`; D-063, MVP-D-059). | 0.16 |
| Jason Jooste | 2026-12-03 | Revised in the MVP phase: R-INT-001, R-FUNC-IMP-001 and R-FUNC-PKG-020 (the packager is a word after `package`, as the importer is after `import`; each importer and packager is also a command of its own; D-064, MVP-D-060). | 0.17 |
| Jason Jooste | 2026-12-03 | Revised in the MVP phase: R-FUNC-IMP-027 (split: a `.venv` or `venv` in the model's directory is found in the MVP, the active environment stays P3; MVP-D-064). | 0.18 |
| Jason Jooste | 2026-12-03 | Revised in the MVP phase: R-FUNC-IMP-028 (brought forward and widened: template entries for empty collections, long forms and unchosen kinds). Added: R-FUNC-IMP-030 (P3: a JSON Schema header line in the suggested config); MVP-D-065. | 0.19 |
| Jason Jooste | 2026-12-03 | Added in the MVP phase, for P2: retries of transient download errors in import and `fetch` (R-FUNC-INF-014, R-FUNC-IMP-020, §2.6; D-049), found by the MVP's success test. §2.6's MVP and P3 rows name the two parts of R-FUNC-IMP-027. Revised: R-FUNC-PKG-007 (the deb installs the accelerator builds through the lock's URLs, passing no index; D-016); R-FUNC-SPEC-023 (under `safe` a bool never becomes a number; D-062, MVP-D-057). | 0.20 |
| Jason Jooste | 2026-12-07 | Revised in the MVP phase: R-INST-001 (ServeMI's CLI distribution is `servemi-cli`); R-BUILD-001 (0.1.0 is uploaded by hand to create the PyPI projects); D-065, MVP-D-070. | 0.21 |

## 1. Introduction

### 1.1 Document Purpose

This SRS defines **what** ServeMI must do across its long-term vision. **How** it is built, and why, is in [vision_design.md](vision_design.md). It is written for the project author, future contributors and authors of independent packagers. Each phase gets its own requirements and design documents, which cite requirements from this document by ID and refine them ([CONTRIBUTING.md](../CONTRIBUTING.md)).

### 1.2 Product Scope

**ServeMI** (*Serve Model Inference*, written `servemi` in code, CLI, package names and env prefixes) is a set of Python CLI tools that turn ML models into ready-to-use packages that can serve them. The central idea is a **complete, declarative specification** (the *spec*) of a model: its environment, artifacts, model code, input/output schema and batching. *Packagers* take the spec, its workspace's code and examples, a package config and a lock file, and generate readable code and packages for a range of serving methods: a Python package, conda, Debian, a REST server, ROS and converted (e.g. ONNX) packages. Docker images can containerise any of them. Artifacts themselves are an input only to conversions; small bundled files ship as package data. The long-term goal is public repositories of open-source models packaged this way, ready for **prototyping**.

**In scope**
- Defining the spec format (the spec schema) and validating specs.
- Importing models from pure Python, MLflow, torchvision/timm, ONNX, Cog or Hugging Face: canonicalising each (the model's own code plus a steps module that import writes) and specifying it in one complete spec, automatically or interactively, with a record of how the spec was made.
- Packaging each spec in several forms, and testing each package.
- The inference-time behaviour of generated packages (CLI, Python API, serve sessions).
- Tooling to package, check and publish whole libraries of models in bulk.

**Out of scope**
- Training, fine-tuning or evaluating models.
- High-performance or production-grade serving: autoscaling, GPU scheduling, dynamic cross-request batching, SLAs.
- Model monitoring, drift detection, A/B testing.
- Streaming inputs or outputs (R-FUNC-SPEC-013).
- Managed hosting of models for third parties.

**Success criteria for the vision.** The numbers *N* and *X* are set after the P2 bulk run gives real data (❓ OPEN-001).
- **Package coverage:** one spec yields working Python, Debian, REST and ROS packages, and Docker images of them, all passing the same examples.
- **Robot deployment:** a packaged model runs on a real robot (ROS 2, offline, ARM) via install + `fetch`, with no hand-written glue.
- **Time to package:** a model from a supported source goes from reference to published package in under *X* minutes of human effort.
- **Scale:** at least *N* models are published on the index, each passing its own `test` in CI.

### 1.3 Definitions, Acronyms, and Abbreviations

| Term | Definition |
|------|------------|
| Archive | A static directory layout that `servemi-archive` publishes into: a PEP 503 index (`simple/`), an apt repository (`apt/`) and an artifact mirror (`artifacts/sha256/<hash>`) (R-FUNC-REPO-005, D-050). |
| Archive mirror | An archive's `artifacts/` directory, which stores every artifact once, by sha256. A generated package lists it after an artifact's upstream source. "ServeMI's mirror" means only the mirror of ServeMI's own hosted archive (P2) (R-FUNC-INF-014, D-049). |
| Artifact | A file the model needs at inference time (weights, tokenizer, config, label map…). |
| Artifact group | A named set of artifacts with relative paths, laid out as one directory and passed to the model's `__init__` as one path in `artifact_paths` (R-FUNC-SPEC-009, R-FUNC-SPEC-010). |
| Artifact manifest | The list in a generated package of every artifact with its checksum, size and sources: its upstream URL if it has one, then the target archive's mirror. Bundled artifacts have no sources (R-FUNC-INF-014). |
| Canonicalise | Import's model track: bring a model from its source form into ServeMI model code: the user's own code, copied into the workspace, and a **steps module** that import writes to adapt it to the spec's IO schema (R-FUNC-IMP-003, D-028). |
| Codec | A component that converts a typed value (tensor, table, Python object) to and from a wire format (JSON first, binary later). The only part of a package that knows the wire format (D-047). Compare *transport*. |
| Configuration scope | One of the four kinds of configuration ServeMI keeps apart: the spec, the package config, runtime config and request parameters (R-FUNC-CFG-003). |
| Default | A value applied automatically to a field that nothing else sets, and logged (R-FUNC-IMP-005). It can only make a package more conservative (`batched: false`), or is a name that cannot make it wrong (a bare MLflow output is named `predictions`). Compare *suggestion*. |
| Derived artifact | An artifact made at packaging time, such as an ONNX export. It is written into the target archive's mirror and never listed in the spec (R-FUNC-INF-012). |
| Environment | The one hardware environment a spec describes: a Python version range, dependencies, device classes, system dependencies, an optional accelerator `index` and an optional `name` (R-FUNC-SPEC-008). A CPU build and a CUDA build of one model are two specs (D-016). |
| Extract | Read spec values from a model's files and code without running it: signatures, type hints, the spec's example files, `MLmodel`, registry configs, source metadata, a declared licence (R-FUNC-IMP-004, D-023). "Infer" is not used in this sense; *inference* always means running a model on inputs. |
| `fetch` / `test` | Commands of every generated package. `fetch` downloads (or takes local copies of) and verifies artifacts, so the package can then run offline (R-FUNC-INF-007). `test` runs the spec's examples (R-FUNC-INF-009). |
| Import | The step from a model (a local path or a source reference) to model code plus a complete spec, written into a new spec workspace: download, canonicalise, specify. One subcommand per importer, e.g. `servemi import timm resnet50.a1_in1k` (R-FUNC-IMP-001). **Automatic** import takes only what it is given and fails listing every gap; **interactive** import (`--interactive`, `-i`) asks. |
| Importer | The ServeMI component for one model source (pure Python, MLflow, timm, ONNX, Cog, HF…) that canonicalises the model and extracts what it can of the spec. |
| Independent packager | A packager written outside ServeMI: a tool of its own that reads a spec through `servemi-spec` (R-REUSE-001) and generates its own kind of package. ServeMI has no plugin interface (D-006). |
| Inference args | Inference-time setup values the model declares as a pydantic class, passed to its `__init__` (or the steps module's `load`) as `inference_args`, recorded in the spec and set through runtime config. `device` is reserved (R-FUNC-SPEC-010, D-017). |
| Integrity block | The spec's top-level `integrity` field: a checksum of the spec's own data and of every code file in its workspace. A hand edit to either makes it mismatch (R-FUNC-SPEC-019, D-024). The package config has one too. |
| IO group | A named IO schema with example requests, kept outside the specs, for models that can stand in for one another. A spec belongs to a group by its IO, never by a field of its own (R-FUNC-SPEC-022, D-061). |
| IO schema | The input, parameter and output schemas of a model together: the part of the spec that defines its inputs, parameters and outputs, with types, shapes and batching. It is the one canonical definition of a model's IO; generated packages expose it as pydantic `Inputs`, `Params` and `Outputs` classes (D-019). Its parts are the *input schema*, *parameter schema* and *output schema*. |
| Lock file | A PEP 751 `pylock.toml` written by `servemi package` into its package run: the exact dependency versions, files and hashes for one target environment (R-FUNC-PKG-015, D-035). |
| Model | The user's inference code plus its artifacts. |
| Model executable, model library | The two uses of a generated Python package. As an executable it is installed on its own with every dependency pinned (the `[pinned]` extra) and run through its CLI. As a library it is imported into the user's own project and installed with the spec's version ranges (R-FUNC-PKG-005, D-035). |
| Package | The output of a packager: one spec packaged in one form (Python package, deb, REST server, ROS package, conda package, ONNX package), as generated source plus the assembled distributable. |
| Package config | Packaging-time config for one package: name, version, env prefix, the target environment, the target archive and packager-specific options. It is generated output like the spec: `servemi package` builds it from the user's `--package-config` files into its package run's `package-config.yaml` (R-FUNC-CFG-004). |
| Package run | The directory one `servemi package` run writes all its output into, `packages/<spec name>/<packager>/<UTC timestamp>/`: the package config and its sidecars, the lock, the generated source, the distributable and, once tested, the test result. `latest` points at the newest run per packager (R-FUNC-PKG-020, D-026). |
| Package wrapper | The one model class a generated package exposes, `Model`, next to its config class `Config` and the IO classes `Inputs`, `Params` and `Outputs`; the names are the same in every package, and the package name says which model it is. Its constructor resolves configuration and artifacts and loads the model through the steps module; it adds `predict`, `predict_batch`, `test` and the classmethod `fetch` (R-INT-022, D-048). |
| Packager | A ServeMI component (`servemi-package-<name>`, e.g. `servemi-package-deb`) that turns a complete spec and a package config into one kind of package. A packager can extend another (R-FUNC-PKG-004). Docker is a separate tool that containerises packages, not a packager (R-FUNC-PKG-008). |
| Packaging | The stage between import and install, run by one command, `servemi package`, in four stages: **config** (resolve the package config), **lock**, **generate** (ServeMI writes the package's source) and **assemble** (standard tools such as `uv build` or `dpkg-deb` produce the distributable). `servemi package test` then tests the result. Conversions run at packaging time (R-FUNC-PKG-014). |
| Parameter | A per-request (per-batch) setting that is not batched data, e.g. a confidence threshold. Always of the python kind. |
| Precedence level | One source of values for a spec, a package config or a set of config values. Levels are merged lowest first, e.g. field defaults, user defaults, extracted values, environment variables, `--config` files, CLI flags (R-FUNC-IMP-010, R-FUNC-CFG-002). |
| Provenance sidecar | A YAML file that records how a document was made: `spec-provenance.yaml` in the spec workspace, `package-config-provenance.yaml` in the package run. In the MVP it holds a `meta` block, including the importer's config and the evidence for an extracted licence; from P3 it also holds each precedence level's values. It is informational: nothing in packaging or validation acts on it in the MVP; packaging only embeds it in the package (R-FUNC-IMP-009, R-BUILD-002). |
| Runtime config | Config an installed package reads at inference, `fetch` and `test` time (device, codec, artifact directory and sources, logging, inference args). |
| Serve session | A process started with `<pkg> serve --stdio` that loads the model once and answers codec-encoded requests on stdin/stdout until its caller closes stdin (R-FUNC-INF-002). |
| Spec | A complete, declarative, serialisable description of a model, sufficient for any packager to produce a working package. Always generated by import (`spec.yaml`). |
| Spec name | `<metadata.name>-<environment.name>`, or just `<metadata.name>` when the environment has no name. It names the spec's workspace directory and its packages (D-016). |
| Spec schema | The pydantic models in `servemi-spec` that define the spec's exact structure and when a spec is complete. Not to be confused with the *IO schema*. |
| Spec workspace | The directory one import run writes all its output into, `specs/<spec name>/<UTC timestamp>/`. `specs/<spec name>/latest` points at the newest run (R-FUNC-IMP-014, D-026). |
| Specify | Import's spec track: extract what it can of the spec from the model, then merge it with the other precedence levels (R-FUNC-IMP-010, D-010). |
| Steps module | The Python module an importer writes into the workspace's `code/`, with three fixed functions: `load(artifact_paths, inference_args)` loads the model and returns what to call, `preprocess` takes the spec's inputs and parameters to what that takes, and `postprocess` takes its return to the spec's outputs. It is import's glue, rewritten by every import, and runs only inside generated packages (R-FUNC-IMP-003, D-028). |
| Suggested config | `suggested-config.yaml`, written by every import into its workspace. It shows everything that shaped the spec: the run's own answers as live values, references to the other `--config` files, and every other applied value commented out with its origin. It always has the suggestions, as `# suggested` lines, and on a failed import every missing field, empty. Users pass it back with `--config`, or copy it out as their own file (R-FUNC-IMP-007, D-025). |
| Suggested package config | `suggested-package-config.yaml`, the package config's counterpart of the suggested config, written by every `servemi package` run (R-FUNC-CFG-004). |
| Suggestion | A guess that could make a package wrong if applied unseen. It is offered as the pre-filled answer to a prompt, or as a commented-out `# suggested` line in the suggested config, and never applied without a person accepting it (R-FUNC-IMP-007, R-FUNC-IMP-008). Compare *default*. |
| Target archive | The archive a package config names in its `archive` field (a `file://` or `https://` URL). It defaults to the user's local file archive at `$XDG_DATA_HOME/servemi/archive/`. It fixes the mirror URL in the package's artifact manifest at generation (D-049). |
| Target environment | The concrete environment one package config targets: a Python version selected from the spec's range, plus the arch and the OS release it sets. Its dependencies are frozen by the lock file (CON-9, D-035). |
| Test result | `test-result.yaml`, written by `servemi package test` into the package run: passed, failed, or "not tested: no <device class> hardware", tied to the hash of the distributable it tested (R-FUNC-PKG-016). |
| Transport | How encoded requests and responses travel between a caller and a package: stdio frames for serve sessions, HTTP for REST, stdin or a file for the CLI. Separate from the *codec*, which decides how values are encoded. A shared-memory transport for large tensors may follow (D-046, D-047). |
| User code directory | The porter's own directory of Python model code, given to import. Import copies its Python files into the workspace's `code/`, beside the steps module, which the spec references (R-FUNC-IMP-003, D-026). |
| Wire format | ServeMI's own versioned request/response format (`{inputs, parameters}` → `{outputs}`), in a single-item and a batch form, carried by a codec (R-INT-023). Its values copy the libraries' JSON forms (numpydantic's tensors, Pandera's records), implemented by ServeMI. It belongs to the text interfaces, not to the Python API. Also called the *canonical* wire format; unrelated to *canonicalise*. |

**Lifecycle stages:** import (download, canonicalise, specify) → packaging (config, lock, generate, assemble) → install (`uv`/`apt` install, `fetch`) → inference. Bare "build" is not used for ServeMI stages. It refers only to third-party tools building something (`uv build`, `docker build`, pip building a wheel from an sdist) (D-009).

### 1.4 References

Only documents that a requirement or constraint relies on are listed (D-055).

**Project documents**

| Reference | Relied on by | Location |
|-----------|--------------|----------|
| Vision SDD | Whole document | [`vision_design.md`](vision_design.md) |
| Contributing guide (the documentation workflow) | §1.1, §1.5, §2.6, R-COMP-001 | [`CONTRIBUTING.md`](../CONTRIBUTING.md) |
| MSRS template (jam01) | Document structure | [`des_req_templates/SRS-Template`](des_req_templates/SRS-Template) |

**Standards**

| Reference | Relied on by | Location |
|-----------|--------------|----------|
| PEP 440: Version identifiers and specifiers | R-FUNC-PKG-005 | <https://peps.python.org/pep-0440/> |
| PEP 503: Simple Repository API | R-FUNC-PKG-007, R-FUNC-REPO-004, R-FUNC-REPO-005 | <https://peps.python.org/pep-0503/> |
| PEP 508: Dependency specifiers | R-FUNC-SPEC-011 | <https://peps.python.org/pep-0508/> |
| PEP 668: Externally managed environments | R-FUNC-PKG-017 | <https://peps.python.org/pep-0668/> |
| PEP 751: Lock files (`pylock.toml`) | R-FUNC-PKG-015 | <https://peps.python.org/pep-0751/> |
| XDG Base Directory Specification | R-FUNC-CFG-002, R-FUNC-INF-008 | <https://specifications.freedesktop.org/basedir-spec/latest/> |
| JSON Schema | R-FUNC-SPEC-016, R-FUNC-SPEC-017 | <https://json-schema.org/> |
| OpenAPI | R-INT-024 | <https://spec.openapis.org/oas/latest.html> |
| ONNX | R-FUNC-PKG-011, R-FUNC-IMP-024 | <https://onnx.ai/> |
| NumPy `.npy` format | R-FUNC-SPEC-012 | <https://numpy.org/doc/stable/reference/generated/numpy.lib.format.html> |
| safetensors | R-FUNC-SPEC-012, R-SEC-004 | <https://github.com/huggingface/safetensors> |
| Apache Parquet | R-FUNC-SPEC-012 | <https://parquet.apache.org/> |

**Key dependencies**

| Reference | Relied on by | Location |
|-----------|--------------|----------|
| pydantic, pydantic-settings | CON-4, R-FUNC-CFG-002, R-FUNC-IMP-010 | <https://github.com/pydantic/pydantic>, <https://github.com/pydantic/pydantic-settings> |
| numpydantic | R-FUNC-IMP-004, R-FUNC-IMP-019, A2 (read by import; generated packages don't depend on it, MVP-D-049) | <https://github.com/p2p-ld/numpydantic> |
| Pandera | R-FUNC-SPEC-015, R-FUNC-IMP-019, A2 | <https://github.com/unionai-oss/pandera> |
| uv | R-FUNC-PKG-005, R-FUNC-PKG-007, R-FUNC-PKG-015, R-FUNC-REPO-007 | <https://github.com/astral-sh/uv> |
| ruff | R-FUNC-PKG-002 | <https://github.com/astral-sh/ruff> |
| onnxruntime | R-FUNC-PKG-011, R-FUNC-IMP-024 | <https://onnxruntime.ai/> |
| MLflow (pyfunc, model signatures, scoring server) | R-FUNC-IMP-020 | <https://mlflow.org/docs/latest/models.html> |
| FastAPI | R-FUNC-PKG-009, R-INT-024 | <https://github.com/fastapi/fastapi> |
| ROS 2 (Humble, Jazzy) | R-INT-025, R-FUNC-PKG-010 | <https://docs.ros.org/> |
| Docker Hub | R-FUNC-REPO-004 | <https://hub.docker.com/> |

**Prior art** (§2.1)

| Reference | Relied on by | Location |
|-----------|--------------|----------|
| Cog (Replicate) | §2.1 | <https://github.com/replicate/cog> |
| BentoML, Truss | §2.1 | <https://github.com/bentoml/BentoML>, <https://github.com/basetenlabs/truss> |

### 1.5 Document Overview

Section 2 gives context, constraints, users and phasing. Section 3 holds the requirements, grouped by template area. Every heading that holds requirements names its ID prefix, e.g. "3.3.2 Security (R-SEC)" (D-055). IDs follow `R-AREA-NNN` (e.g. `R-INT-010`), with a feature sub-prefix for functional requirements (§3.2). IDs are never reused or renumbered (D-054, [CONTRIBUTING.md](../CONTRIBUTING.md#ids-and-open-questions)). Section 4 maps requirements to verification. Appendix A lists the open questions. Keywords: **shall** = mandatory, **should** = expected unless justified, **may** = optional.

## 2. Product Overview

### 2.1 Product Perspective

ServeMI is a new, standalone product. It sits between *model sources* (research code, Hugging Face, MLflow registries, Cog repos) and *serving environments* (a developer's shell, Python scripts, Docker hosts, ROS robots).

```
 Model sources                 ServeMI                          Packages
┌──────────────┐   import   ┌───────────────┐   package     ┌────────────────────┐
│ Python code  │──────────▶ │ spec workspace│─────────────▶ │ Python pkg (index) │
│ MLflow       │            │ model code +  │               │ Debian pkg (apt)   │
│ timm/tv, ONNX│            │ complete spec │               │ REST server        │
│ Cog, HF      │            └───────────────┘               │ ROS node           │
└──────────────┘                    ▲                       │ Conda / ONNX pkg   │
            user defaults / config files / env / flags      │ (+ Docker images)  │
                                                            └────────────────────┘
```

How it differs from prior art:
- **MLflow pyfunc:** one generic scoring server reads the model's signature at call time and coerces requests to it. In practice (observed with MLflow 2.20–3.4) signatures are often missing or ambiguous: `ColSpec` outputs don't say whether they are a DataFrame, a list of dicts or a Series, and `infer_signature` fixes every dimension but the first from one example. `bytes` and `datetime` values nested in pydantic models are rejected over JSON. There is no per-model contract: the documented endpoints are only `/invocations`, `/ping`, `/health` and `/version`, and nothing maps to ROS. By default a model is served in a virtualenv rebuilt from its logged dependencies, which needs network access. ServeMI states everything up front in the spec, fails an import on anything unknown, **generates explicit code** per model, and derives every interface from one contract.
- **Cog, BentoML and Truss** go from Python type hints to an internal schema to one served form. ServeMI goes from one spec to **many packages**, including non-Python ones (ROS), and packagers extend each other.
- The goal is prototyping: getting a model "installed and callable" quickly. Performance is not a priority.

Ownership: Jason Jooste, the sole developer. No SLAs.

### 2.2 Product Functions

- **Import:** take a model, local or by reference, from pure Python, MLflow, torchvision/timm, ONNX, Cog or Hugging Face. Canonicalise it into ServeMI model code and specify it (D-010) in one complete, validated spec, automatically or interactively, in a new spec workspace that records how the spec was made.
- **Package:** generate readable packages of each kind from the spec and a package config, assemble them, and check them in a clean environment.
- **Serve (through generated packages):** call models from a CLI using JSON, from Python, or over REST or ROS. A serve session keeps the model loaded across many requests.
- **Publish at scale:** package and check whole model libraries in bulk, and publish them to package repositories and as Docker images.

### 2.3 Product Constraints

| ID | Constraint | Kind |
|----|-----------|------|
| CON-1 | ServeMI itself shall be implemented in Python. | Mandatory, internal |
| CON-2 | ServeMI shall be released under the MIT licence, apart from the files it copies into generated packages (R-COMP-001). | Mandatory, internal |
| CON-3 | The project shall prioritise clarity and coverage over serving performance. | Mandatory, internal |
| CON-4 | pydantic (v2) is the schema and config foundation everywhere: the spec models, the IO kinds (with numpydantic, where a model uses it, for tensor annotations, and Pandera for tables), generated IO schemas, and config (pydantic-settings) in ServeMI and in generated packages. | Mandatory, internal |
| CON-5 | The project is maintained by one person in their spare time. Scope per phase must fit that. | Mandatory, organisational |
| CON-6 | ServeMI publishes generated model packages to its own repositories on free or cheap hosting, never to public community indexes (PyPI, conda-forge), which are not meant for hundreds of generated packages. ServeMI itself is on PyPI. Container images may go to a public registry (Docker Hub). Storage and bandwidth for a small operation are limited, so large artifacts are never bundled in Python or deb packages (R-FUNC-INF-007); only small files under the bundled size cap are (R-FUNC-SPEC-009). Images include weights (R-FUNC-PKG-008), and the archive mirrors artifacts (R-FUNC-REPO-006). | Mandatory, organisational |
| CON-7 | Robotics is a key use case. Once installed, generated packages must run with **no network access** (R-REL-003). | Mandatory, external |
| CON-8 | ServeMI and generated packages support **Linux only** (x86_64, plus arm64 from P3). Other platforms are untested and unsupported. Docker is readily available for other use cases. | Mandatory, internal |
| CON-9 | **Spec-centric principle:** the spec is the single source of truth about the model. The package config holds only what is specific to one package: packager mechanics that mean nothing outside that kind of package (package name, Ubuntu release, ROS distro, target archive), and **selections** from ranges or sets the spec declares (e.g. the target Python from the spec's range), validated against it. Deployment-specific values belong in runtime config. **Test for a new field:** could two package configs for the same spec set it differently and both be correct? If not, it belongs in the spec. | Mandatory, internal |
| CON-10 | **The spec defines the runtime's behaviour:** a generated package accepts nothing beyond the exact form its spec declares unless the spec says so; what it casts is the spec's `io.casting` (R-FUNC-SPEC-023, D-062). No flexibility of a library may creep through unstated. | Mandatory, internal |

### 2.4 User Characteristics

**Primary user: the repository maintainer.** Every workflow must be automatable from day one: user defaults, config files (`--config`, `--package-config`), environment variables and flags, deterministic output, CI-friendly commands. Interactive use is secondary. The other user classes are served too, but when needs conflict, the repository maintainer's needs win.

| User class | Description | Expertise | Main goal |
|-----------|-------------|-----------|-----------|
| **Model porter** | Packages a model they did not write (e.g. a paper's repo), as a porter brings software to a new platform. | Moderate Python (including pydantic-settings, §2.4), moderate ML | Get a complete spec and a working package with as little effort as possible. |
| **Model author** | Packages their own model as part of their workflow. | Strong ML and Python | Ship their model in many forms at once. |
| **Model consumer** | Installs a generated package and calls it, often from scripts or other programs, either as an executable or as a library. | Variable; may not know ML; no pydantic-settings knowledge assumed | Install it, call it with JSON or Python, no surprises; read the package's code without learning ServeMI. |
| **Independent packager author** | Writes their own packager on top of the spec, outside ServeMI (D-006). | Strong Python | A complete, documented spec they can load with `servemi-spec` and generate from, without touching ServeMI. |
| **Repository maintainer** | Runs bulk packaging and publishing. Initially the project author. | Strong Python, moderate ML | Automatable, reproducible packaging and publishing of a huge library of ML models. |

**Model consumers versus everyone else.** Every user class that works with ServeMI's commands and config files (model authors, porters, packagers using ServeMI's packagers, ServeMI's own developers) is expected to know pydantic-settings, which those tools are built on and stay consistent with (D-030). Independent packager authors work from `servemi-spec` alone (D-006) and need it only as far as that library's pydantic models go. Model consumers only meet the generated packages, and need no such knowledge: a package's command line is plain `argparse`, its Python API plain classes, and its code reads without ServeMI's source (R-FUNC-PKG-002, D-003, D-048).

### 2.5 Assumptions and Dependencies

| # | Assumption / dependency | Impact if false |
|---|------------------------|-----------------|
| A1 | Most prototyping-grade models can be described by a finite, declarative spec plus their own code and a small steps module. | The spec turns into a programming language. Scope creep. |
| A2 | pydantic stays maintained, and so do Pandera for table columns and (for importing a model's annotations) numpydantic for tensor shapes and dtypes. | We would need our own schema layer. |
| A3 | Model consumers either run Linux (x86_64/arm64), including robots and containers, or have Docker available to run Linux images (R-FUNC-PKG-008). | Users without Linux or Docker can't use the packages (CON-8). |
| A4 | A static index on a free host (GitHub Pages or similar) can serve a large number of small packages (code plus bundled files), and cheap object storage can hold the archive mirror (D-049). | We fall back to cheap object storage for the packages too, and accept a small cost. |
| A5 | Upstream artifact hosts (HF Hub, project URLs) keep serving the files we reference. | Sources the user adds come first anyway (R-FUNC-INF-014). After upstream, `fetch` falls back to the archive's mirror, or takes a local copy (R-FUNC-INF-011). Checksums detect changed files. |
| A6 | CI runners exist for the device classes of the packages we publish. | Packages that need hardware CI lacks (e.g. CUDA without GPU runners) can be built and tested locally but not published (R-FUNC-REPO-002, D-036). |

### 2.6 Apportioning of Requirements

Phases, in order. Each phase branch has its own requirements and design documents, which cover every requirement tagged with it; feature branches have none ([CONTRIBUTING.md](../CONTRIBUTING.md#phase-documents)).

Each row summarises its phase; a requirement's own Phase column is authoritative.

| Phase | Theme | Requirements (summary) |
|-------|-------|------------------------|
| **MVP** | Two importers, three packages | Spec core (R-FUNC-SPEC-001–012, R-FUNC-SPEC-014–020, R-FUNC-SPEC-023: tensor, table and python kinds, one casting rule, field descriptions, Python dependencies and the accelerator index, the integrity block, `cpu` only). Automatic import with defaults, spec workspaces, the suggested config and `meta`, a virtual environment in the model's directory (R-FUNC-IMP-001–007, R-FUNC-IMP-009–013, R-FUNC-IMP-027, R-FUNC-IMP-028, R-FUNC-IMP-014, MVP parts). Pure-Python and MLflow sources (R-FUNC-IMP-019, R-FUNC-IMP-020). Python packager with the `[pinned]` extra (R-FUNC-PKG-005, R-FUNC-PKG-013). `import-and-package` (R-FUNC-PKG-018). `servemi package` with package runs, lock files and `servemi package test` (R-FUNC-PKG-015, R-FUNC-PKG-016, R-FUNC-PKG-020). Debian packager for noble on amd64 with a private environment (R-FUNC-PKG-007, R-FUNC-PKG-017). REST packager with `/predict`, `/predict_batch`, `/health`, `/metadata` and OpenAPI (R-FUNC-PKG-009, R-INT-024, R-SEC-003, R-FUNC-SPEC-017). Packager composition (R-FUNC-PKG-004). Inference: CLI, package wrapper with generated docstrings, serve session, `fetch` with ordered sources, `test` and the install check (R-INT-022, R-INT-026, R-FUNC-INF-001–011, R-FUNC-INF-013, R-FUNC-INF-014). Generated test wrapper (R-FUNC-PKG-012). Configuration, including the generated package config and unknown env vars (R-FUNC-CFG, MVP parts). A local `servemi-archive` with its mirror (R-FUNC-REPO-005, R-FUNC-REPO-006 local). A README model card with attribution (R-ML-001, MVP part). Doc snippets run in CI (R-MAINT-003). JSON codec, x86_64 only. See D-053. |
| **P2** | Bulk repositories | **First, before the bulk work:** ServeMI's own Python index and hosted archive mirror (R-FUNC-REPO-004, R-FUNC-REPO-006 hosted, ❓ OPEN-002), so generated packages install from a hosted index instead of local paths. torchvision/timm importer (R-FUNC-IMP-021). Bulk packaging, testing and publishing with licence extraction and review, and verified dependency ranges for key libraries (R-FUNC-REPO-001–004, R-FUNC-REPO-007). Edge testing of dependency ranges (R-FUNC-PKG-019). Full model cards and package versioning (R-ML-001, R-ML-002). IO groups for models that share an interface, with their shared example requests (R-FUNC-SPEC-022, R-FUNC-IMP-029, ❓ OPEN-006). Retries of transient download errors in import and `fetch`, found by the MVP's success test (R-FUNC-INF-014, R-FUNC-IMP-020, D-049). |
| **P3** | Containers and apt | arm64 support and CI for everything (R-PORT-001). jammy and arm64 debs and the apt repository (R-FUNC-PKG-007, R-FUNC-REPO-004). apt system dependencies in the spec and the README's apt command (R-FUNC-SPEC-008, R-FUNC-PKG-005). Docker containerising tool and images for every model on Docker Hub (R-FUNC-PKG-008, R-FUNC-REPO-004, ❓ OPEN-003). The CUDA device class (R-INT-010, R-INT-011). Interactive import with prompts and suggestions (R-FUNC-IMP-008, R-INT-003). Per-level provenance, level names in errors and the mixed-kind hint (R-FUNC-IMP-009, R-FUNC-IMP-011, R-FUNC-IMP-013, R-INT-004, R-FUNC-CFG-006). Import assistance: override warnings, device-like field warning, `__init__` file-path warning, one entry per key in the suggested config (R-FUNC-IMP-026), automatic detection of the active virtual environment (R-FUNC-IMP-027, its P3 part), a JSON Schema header line in the suggested config (R-FUNC-IMP-030), a short comment on every spec entry (R-FUNC-SPEC-021), import scan, a wider range of signatures including `TypedDict` and dataclass IO (R-FUNC-IMP-019, R-FUNC-IMP-015–018, R-FUNC-IMP-025, R-FUNC-IMP-026, R-FUNC-IMP-027). Commented-out user config files (R-FUNC-CFG-007). The flag reference linked from `--help` (R-INT-005). The spec reference generated from the spec schema (R-MAINT-004). An explanation of the environment's `index` field in the user documentation (R-MAINT-005). Codecs as a library (R-REUSE-002). Unsafe-format warnings (R-SEC-004). Timings (R-OBS-003). Review of hand-edited specs (❓ OPEN-004). **CLI review:** the whole CLI of ServeMI and of generated packages (tool arguments, flags, namespacing, help output, a flag/env spelling for `!replace`, entry removal) is reviewed when the full interactive CLI is built (D-030). |
| **P4** | Robotics and interchange | ROS packager (R-FUNC-PKG-010, R-INT-025). ONNX packager (R-FUNC-PKG-011, R-FUNC-PKG-014) and derived artifacts (R-FUNC-INF-012). Binary codecs (R-FUNC-INF-006). Fewer tensor copies (R-PERF-002). |
| **P5** | Conda | Conda packager (R-FUNC-PKG-006) and conda system dependencies (R-FUNC-SPEC-008). |
| **P6** | More importers, migration | Cog (R-FUNC-IMP-022), Hugging Face (R-FUNC-IMP-023), ONNX import (R-FUNC-IMP-024). Config migration (R-CM-002). |
| **Vision** | No phase yet | Streaming stays out of scope (R-FUNC-SPEC-013). More converting packagers, e.g. TensorRT (R-FUNC-PKG-014). |

## 3. Requirements

Format: `ID | Statement | Phase | Verify` (T = Test, A = Analysis, I = Inspection, D = Demonstration).

### 3.1 External Interfaces

#### 3.1.1 User Interfaces (R-INT)

ServeMI has no GUI. It has three user interfaces: import and packaging through the `servemi` CLI, publishing through `servemi-archive`, and inference through the generated packages (CLI, Python API, REST, ROS).

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-INT-001 | ServeMI shall provide a CLI covering import and packaging (each importer and packager is also a command named after its distribution, D-064): `import <importer>` (one subcommand per importer), `package <packager>` (config, lock, generate and assemble in one run, R-FUNC-PKG-020), `package test` (R-FUNC-PKG-016), `import-and-package` (R-FUNC-PKG-018), `spec validate`, and from P6 `migrate` (R-CM-002). | MVP / P6 (`migrate`) | D |
| R-INT-002 | Every ServeMI command shall be runnable non-interactively. Commands prompt only with `--interactive` / `-i` (R-FUNC-IMP-008). `-i` with a stdin that is not a terminal fails at once ("--interactive needs a terminal; run without -i for an automatic import"), and nothing is written. | MVP | T |
| R-INT-003 | In interactive import, each prompt shall show the field's path, its expected type and its suggestion, if any. Accepting a suggestion records it as an answer. | P3 | D |
| R-INT-004 | CLI errors shall name the offending spec field or input path (e.g. `inputs.image.shape[1]`) and say what was expected. From P3, errors about spec values shall also name the precedence level that supplied the value (R-FUNC-IMP-011). | MVP / P3 (level) | T |
| R-INT-005 | The flags that set spec and package-config fields (R-FUNC-IMP-010, R-FUNC-CFG-006) shall be hidden from `--help`. Their full reference is a docs page, which `--help` links to at the top from P3. Flags are kebab-case, including field paths (`--inference-args.batch-size`); YAML keys and env vars keep snake_case. | MVP / P3 (link) | I |

#### 3.1.2 Hardware Interfaces (R-INT)

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-INT-010 | The spec shall declare the **device classes** the model supports (e.g. `cpu`, `cuda`) in its environment (R-FUNC-SPEC-008). Version compatibility is expressed only through dependency ranges. The spec shall not declare resource minimums (VRAM/RAM). One spec describes one hardware environment, so a CPU and a CUDA build of a model are two specs and two packages (D-016). | MVP (cpu) / P3 (cuda) | I |
| R-INT-011 | Generated packages shall use the device selected in runtime config, from those the spec's device classes list. The device reaches the model only through the reserved `device` field of its inference args (R-FUNC-SPEC-010), as a string such as `"cpu"` or `"cuda:0"`. A model whose spec supports more than `cpu` must declare that field, and setting `inference_args.device` directly is rejected. If the hardware is unusable, packages shall fail with a clear message rather than silently falling back. | MVP (cpu) / P3 (cuda) | T |

#### 3.1.3 Software Interfaces (R-INT)

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-INT-020 | The generated CLI shall accept a JSON request on stdin or from a file (`--input-json <path>`), and write a JSON response to stdout. Logs go to stderr. | MVP | T |
| R-INT-021 | The generated CLI shall use documented exit codes, distinguishing at least: success, invalid input, model error and environment/setup error. | MVP | T |
| R-INT-022 | Generated Python packages shall expose a typed Python API under the same names in every package: one **package wrapper**, `Model`, its config class `Config`, and the pydantic `Inputs`, `Params` and `Outputs` classes generated from the IO schema, with their batch forms (`InputsBatch`, `OutputsBatch`); the package's module name says which model it is (`import servemi_model_knn_model_v2 as knn`). The package wrapper's constructor resolves configuration and artifacts, verifies them and loads the model through the steps module (R-FUNC-IMP-003). Its only prediction methods are `predict(inputs: Inputs, parameters: Params \| None = None) -> Outputs` for one item and `predict_batch` with the batch forms (R-FUNC-SPEC-007); `parameters` may be left out when every parameter has a default (R-FUNC-SPEC-006). `test()` is an instance method and `fetch()` a classmethod. `Model(**fields)` uses the config class defaults plus the fields given, and reads no config files and no config env vars; platform locations (the XDG base directories, `HOME`) are resolved as usual, e.g. for the default `artifacts_dir`. `Model.from_env(**fields)` first reads the config precedence levels, config files included, as the CLI does (R-FUNC-CFG-002). The config class (`Config`, a pydantic model with `validate_assignment`) has the same public `from_env` and may be passed as `config=` (D-048). | MVP | T |
| R-INT-023 | ServeMI shall define its **own** versioned, documented wire format (`{inputs, parameters}` → `{outputs}`), with a single-item form and a batch form, used by the CLI, serve sessions, the examples `test` reads and REST; the Python API holds in-memory values and has no wire form of its own (D-047). ROS uses the `.srv` types generated from it (R-INT-025). | MVP | I |
| R-INT-024 | The generated REST server shall expose `POST /predict` and `POST /predict_batch` (the canonical wire format's two forms), `GET /health` and `GET /metadata`, plus the **OpenAPI** document FastAPI derives from the generated pydantic models, checked in tests against the exported JSON Schema (R-FUNC-SPEC-017). | MVP | T |
| R-INT-025 | The generated ROS node shall expose the model as a **ROS 2 service**, with `.srv`/`.msg` files generated from the IO schema into an interface package. Topics and actions are not provided. The mapping of unions and optionals is set in the requirements document of the phase that covers it. | P4 | D |
| R-INT-026 | **Generated docstrings:** the package wrapper, `predict`, `predict_batch`, `from_env` and the `Inputs`, `Params` and `Outputs` classes shall carry docstrings generated from the spec: the model's description (and, on the package wrapper only, a pointer to the README's model card); each input, parameter and output with its kind, type, shape and bounds, default and description (R-FUNC-SPEC-020); single versus batch calls and whether the model batches natively; and, on the package wrapper, `predict` and `predict_batch`, a call example built from the spec's first example that has no file reference (`model.predict(Inputs(…), Params(…))`; D-060). | MVP | I |

### 3.2 Functional

Functional IDs carry a feature sub-prefix: `R-FUNC-<GROUP>-NNN`, numbered from 001 within each group (D-054). The groups are `SPEC` spec, `IMP` import, `PKG` packaging, `INF` inference, `REPO` repositories and `CFG` configuration. A new requirement takes the next number in its group. A bare group prefix (e.g. `R-FUNC-IMP`) refers to the whole group.

#### 3.2.1 Spec (R-FUNC-SPEC)

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-FUNC-SPEC-001 | ServeMI shall define a spec format describing a model's metadata, environment, artifacts, model code and inference args, named record types (`$defs`), IO schema (inputs, parameters, outputs) and batching, examples, and its integrity block. Spec files are **YAML only**, read with a strict loader. `servemi-spec` also offers JSON (de)serialisation for tools that move specs in memory or over the wire (R-REUSE-001); there is no CLI support for JSON files. | MVP | T |
| R-FUNC-SPEC-002 | ServeMI shall reject any spec that is incomplete or inconsistent. A spec that passes validation is **complete**; packagers shall need no defaults of their own. | MVP | T |
| R-FUNC-SPEC-003 | Every spec shall carry a schema version equal to the **ServeMI major version** that defines it (`servemi_spec: "1"`). ServeMI shall reject versions it does not support, pointing to a re-import, and from P6 to `servemi migrate` for config files (R-CM-002). Within a major version, spec changes shall only be additive. While ServeMI is 0.x the spec version is `"0"`, and as SemVer allows for 0.x, a 0.x minor release may change it incompatibly; 1.0 brings spec version `"1"` and a re-import. | MVP | T |
| R-FUNC-SPEC-004 | The IO schema is the **one canonical definition** of a model's inputs, parameters and outputs. Its top levels shall be mappings of named inputs and named outputs, and the wire format, the generated `Inputs` and `Outputs` classes (R-INT-022) and every interface use the same names. Model code is mapped onto it at import (R-FUNC-IMP-019): nothing runs between the wire and the model but decoding, validation, batching and the steps module (R-FUNC-IMP-003), which holds the source's own processing and, for a pure-Python class, adapts only the shape (D-019, D-027, D-028). | MVP | T |
| R-FUNC-SPEC-005 | Every input and output shall be exactly one of three **kinds**: `tensor`, `table` or `python`, each with its own strict schema. Parameters and inference args are always of the python kind (R-FUNC-SPEC-006, R-FUNC-SPEC-010). Kinds do not nest: tensors and tables appear only as top-level fields. Encoded images, audio and video (files such as PNG or WAV) are `bytes` plus user code; decoded arrays are tensors. | MVP | T |
| R-FUNC-SPEC-006 | The IO schema shall support **parameters**: named, typed, non-batched values of the python kind that apply to a whole call, in a namespace separate from inputs. In Python they travel as one argument: callers pass a generated `Params` instance (R-INT-022), and the model receives it validated, with defaults filled in, as an instance of the pydantic class it declares for it (R-FUNC-IMP-019). `device` in inference args is reserved and filled by ServeMI (R-FUNC-SPEC-010). Later reserved fields follow the same pattern (D-018). | MVP | T |
| R-FUNC-SPEC-007 | Batching is first-class for inputs and outputs. Each kind defines one batch item (tensor: the first dimension; table: a row; python: a list element). The caller says whether a call is one item or a batch: `predict` and `predict_batch` in Python, `/predict` and `/predict_batch` in REST, a tagged frame in serve sessions, `--batch` in the CLI. The single-item and batch schemas differ accordingly (the batch form adds the batch dimension or list). The spec declares whether the model's `predict` accepts batches natively. If it does not, the generated code loops over a batch; if it does, a single item is wrapped into a batch of one and unwrapped on the way out. | MVP | T |
| R-FUNC-SPEC-008 | The spec shall declare one runtime **environment**: a Python version range, Python dependencies with version ranges, device classes, system dependencies (apt, conda), an optional accelerator **`index`** (a package index URL, e.g. the PyTorch CPU index) and an optional **`name`** (e.g. `cpu`, `cu124`; unset by default). A CPU and a CUDA build of one model are two specs from two imports (D-016). The package config selects the target Python from the spec's range and sets the arch and OS release as packager mechanics (CON-9). | MVP (Python, index) / P3 (apt) / P5 (conda) | I |
| R-FUNC-SPEC-009 | The spec shall list every artifact with a logical name, a source, a checksum and a size. A source is either an **upstream** URL, pinned to an immutable revision where one exists (e.g. `https://huggingface.co/<repo>/resolve/<commit>/<file>`), or **`bundled`**: a small file shipped as package data, under a size cap set in the MVP requirements document (example files fall under the same cap, R-FUNC-SPEC-012). A local path or `file://` URL is allowed only while developing. The MVP accepts `https://` and local sources (a local path, a `file://` URL, or an `http://` URL to a loopback host, as development MLflow tracking servers use; D-049); other schemes (`s3://`, `hf://`, `gs://`) fail clearly as not implemented and can be added later without changing the spec format. Mirrors are never listed in the spec; the package's artifact manifest adds them (R-FUNC-INF-014). Artifacts may form an **artifact group**, laid out as one directory and passed to the model's `__init__` as one path (R-FUNC-SPEC-010). Derived artifacts are never listed in the spec (R-FUNC-INF-012). | MVP | T |
| R-FUNC-SPEC-010 | **Model contract:** the spec shall name the code directory in its workspace (`model.code.dir`, R-FUNC-IMP-014), the user's class in it (pure Python) and the steps module import wrote (R-FUNC-IMP-003). A user class is constructed as `__init__(self, artifact_paths, inference_args)` and called through `predict`; the steps module of any other source takes the same arguments in `load(artifact_paths, inference_args)`. Neither is configurable. `artifact_paths` is a typed class (a pydantic model or dataclass) with one `Path` field per artifact or artifact group, which the model receives as resolved absolute paths, whether bundled or fetched. `inference_args` is a pydantic class the model declares for inference-time setup values, of the python kind; the spec records its schema (R-FUNC-SPEC-016) and runtime config sets its values (R-FUNC-CFG-003). If it declares the reserved `device` field, ServeMI fills it with the device chosen in runtime config (R-INT-011) (D-017). | MVP | T |
| R-FUNC-SPEC-011 | The spec shall carry metadata: name, version, description, authors, model licence, source/citation and tags. `metadata.name` is lowercase letters, digits and single hyphens, starts with a letter and is at most 64 characters, so it is a valid PEP 508 name and maps cleanly to the package name and the env prefix; the package's distribution, import name, command and system paths are the name with the prefix `servemi-model-` (`knn-model` is `servemi-model-knn-model`, D-063; the package wrapper is `Model` in every package, D-048). `environment.name` follows the same rules, at most 16 characters. | MVP | T |
| R-FUNC-SPEC-012 | The spec shall include **at least one example request**, optionally with an expected response (with float tolerances). Example values may be inline or typed files per input (`.npy` or safetensors for tensors, JSON for python values, Parquet, preferred over CSV, for tables). Example files are bundled: each has its own sha256 in the spec and must fit under the bundled size cap; a larger one fails import with a hint to use a smaller input (crop, downscale, random data of the minimum shape). Import copies them into the workspace's `examples/` (R-FUNC-IMP-014). `test` (R-FUNC-INF-009) checks that every example runs and validates against the output schema, and compares outputs where expected ones are given. Import also extracts from the examples (R-FUNC-IMP-004, D-020). | MVP | T |
| R-FUNC-SPEC-013 | Streaming (generator outputs, stream-to-stream) is **out of scope** and places no constraints on the design. The model is a stateful object, but any other stateful interaction (conversations, context carried between calls) is out of scope. | Vision | — |
| R-FUNC-SPEC-014 | **Tensor kind:** declares dtype and shape. As an input or output, the batch is the first dimension. Every other dimension is fixed, or **resizable** with explicit `min`/`max`. A resizable dimension may change between requests but is the same for every item in a batch (no ragged batches). Values breaking the declared sizes or bounds are rejected. | MVP | T |
| R-FUNC-SPEC-015 | **Table kind:** declares named columns with scalar Python types. As an input or output, a batch item is one row. No resizable or ragged columns. In model code a table is a pandas DataFrame annotated with a Pandera schema class, from which import extracts the columns (D-015). In JSON a table is a list of row objects (`[{"age": 31, "city": "Oslo"}, …]`), and a single item is one object (D-015). | MVP | T |
| R-FUNC-SPEC-016 | **Python kind:** the type is a restricted subset of JSON Schema, in the form pydantic's `model_json_schema()` exports: `type`, `items`, `prefixItems`, `anyOf`, `enum`/`const`, `minimum`/`maximum`, `minLength`/`maxLength`, `pattern`, `format` (`date-time`, `date`, `time`), `contentEncoding: base64`, `$defs`/`$ref`, `default` and `description`, plus the keywords pydantic's export of these forms needs (object properties and maps, list and tuple lengths, strict bounds), as the MVP design document fixes (D-012); anything else is rejected, naming the field. `bytes` are base64 in JSON, and `datetime`, `date` and `time` are ISO 8601, datetimes timezone-aware. **Named record types** are the spec's `$defs`, referenced with `$ref`. Arbitrary classes and custom validators are not allowed. ServeMI generates exact pydantic annotations from the subset, and the generated model's exported JSON Schema shall equal the stored one, tested for every spec. Parameters and inference args use the same subset. As an input or output, a batch is a list of values (D-012). | MVP | T |
| R-FUNC-SPEC-017 | ServeMI shall export the JSON Schema of the whole request and response, in both the single-item and the batch form, built from the fields' stored schemas (R-FUNC-SPEC-016) and the tensor and table kinds. | MVP | T |
| R-FUNC-SPEC-018 | `bytes` values shall be base64-encoded in JSON (one pinned variant of base64) and carried natively by binary codecs. The generated CLI shall offer `--input-file <field>=<path>` to fill a bytes field from a file. | MVP | T |
| R-FUNC-SPEC-019 | **Integrity block:** every spec shall carry a top-level `integrity` field, written by import and not settable through any precedence level. It holds the checksum of the spec's data without this field (over a canonical serialisation, so comment or whitespace changes pass and value changes don't) and the checksum of every code file in the spec's workspace (the copied user code and the steps module). A spec whose integrity block is missing or doesn't match is rejected by `spec validate` and `servemi package` (R-FUNC-IMP-013). `servemi-spec` exposes the check as a library function (D-024). | MVP | T |
| R-FUNC-SPEC-020 | Every input, output, parameter, inference arg and record-type field may carry a **description** (in the JSON Schema `description` for the python kind, a `description` key for tensors and tables). Descriptions reach the generated docstrings (R-INT-026), JSON Schema and OpenAPI. Interactive import asks for them; automatic import writes a missing input or output description as an explicit `null` and warns once per field, and never fails (design MVP-D-048). | MVP | T |
| R-FUNC-SPEC-021 | The spec file shall explain each entry in a short comment drawn from the schema (what the field is for, and for an empty one what to put there), so that a reader sees what every field, set or empty, means. The comments are not part of the spec's content: they never change its integrity hash, and a spec read back without them is the same spec. | P3 | I |
| R-FUNC-SPEC-022 | ServeMI shall support **IO groups**: a named IO schema (inputs, parameters, outputs and the named record types they use) with example requests, kept in the specs directory outside any spec, so that models with one interface can stand in for one another. A spec's membership is never recorded in the spec: grouping a spec changes neither its content nor its integrity block, and one spec may belong to several groups. A group's examples are requests only, since expected responses differ between models and stay in each spec; inference args are not part of a group, since they are per-model setup. How membership is decided, whether members may extend a group, and what interface generated packages offer for a group are open (❓ OPEN-006, D-061). | P2 | T |
| R-FUNC-SPEC-023 | **Casting:** the spec shall state, in one `io.casting` field, what a package does with a value that isn't exactly the declared form, for inputs and outputs alike: `safe` (the default) casts a tensor or table column where numpy calls the cast safe, except that a bool never becomes a number (as in the spec's JSON Schema), and accepts lists for arrays; `exact` casts nothing. Python-kind values are never converted (CON-10, D-062). | MVP | T |

#### 3.2.2 Import (R-FUNC-IMP)

`servemi import <source> <ref>` takes a model to model code plus a complete spec in one run, written into a new spec workspace: **download** (if remote), **canonicalise** (the model track) and **specify** (the spec track). Spec values come from precedence levels merged in one order (R-FUNC-IMP-010), and the workspace records how the spec was made (D-022, D-026, D-030). Automatic import is lean and strict; interactive import is strict but helpful.

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-FUNC-IMP-001 | ServeMI shall provide one import subcommand per importer. Each takes a model, given as a local path or a source reference, to model code plus a complete spec in one run: download if remote, canonicalise, then specify. Examples: `servemi import python ./knn`, `servemi import mlflow models:/knn/3`, `servemi import timm resnet50.a1_in1k`; each importer is also a command named after its distribution (`servemi-import-python ./knn`, D-064). Per-importer flags live on their subcommand. | MVP | T |
| R-FUNC-IMP-002 | Import shall download remote model files only into a working cache, for extraction and checksums. Where the source publishes a hash for a file (e.g. the sha256 of an HF Hub LFS file), the download shall be verified against it. Import shall report files whose checksums differ from those in the spec of the newest successful run of the same spec name (its workspace history); this is a report, not a precedence level. Spec artifacts shall still point to their upstream sources; mirrors are added in the package's artifact manifest (R-FUNC-SPEC-009, R-FUNC-INF-014). | MVP | T |
| R-FUNC-IMP-003 | **Canonicalise:** import shall copy the Python files (`*.py`, plus `py.typed`) of the user code directory into the workspace's `code/`; any other file is skipped with a warning suggesting it be declared as a `bundled` artifact, unless it is already declared bundled or as an example. It then writes a **steps module** beside them with three fixed functions: `load(artifact_paths, inference_args)`, which loads the model and returns what to call (the user's class constructed, or the source's loader: `mlflow.pyfunc`, timm, an HF pipeline, an onnxruntime session); `preprocess`, which takes the spec's validated inputs and parameters to what that callable takes; and `postprocess`, which takes its return to the spec's outputs. Any processing a source needs is plain Python in these functions (D-028). When a higher precedence level overrides IO extracted from the user's class, the steps module passes the spec's inputs on in the shape the class declares, with no casts, renames or conversions (D-027). The steps module is generated output, rewritten by every import; to customise it, the porter writes their own pure-Python class, which import then maps. Import never runs it. | MVP | T |
| R-FUNC-IMP-004 | **Specify:** import shall extract every spec field it can from the model's files and code without running it (type hints, numpydantic and Pandera annotations, the spec's example files, source metadata) and report exactly which fields are still missing. Extraction reads only the model's files at a resolved revision and the libraries whose versions `meta` records; a value that depends on the local environment is only a suggestion, written to the suggested config. Facts from two extractors (e.g. a signature and an example file) must agree, or import fails naming both. Where a source's format leaves a semantic choice open, the importer decides it by extraction, by an importer setting, or by normalising in the steps module (R-FUNC-IMP-020), never by a guessed default (D-023, D-020). | MVP | T |
| R-FUNC-IMP-005 | **Defaults:** a field that nothing else sets and that has a default (§1.3) shall get it, and import shall log every default it applied at info level. Defaults are written into the spec as explicit values; a complete spec never contains implicit defaults. | MVP | T |
| R-FUNC-IMP-006 | **Automatic import** (the default) shall take values only from the precedence levels of R-FUNC-IMP-010, and never apply a suggestion. If any field is still missing, it shall fail, list every missing field and write an incomplete suggested config (R-FUNC-IMP-007). If the spec name is not known (no `metadata.name`), import writes nothing at all and its error lists the missing fields (R-FUNC-IMP-014). | MVP | T |
| R-FUNC-IMP-007 | **Suggested config:** every import shall write `suggested-config.yaml` into its workspace, successful or not, in plain nested YAML. Its live values are the run's prompt answers and flags, plus the live values of any suggested config it was given as an input; every other `--config` file is referenced by a `# config: <path>` line, not copied. Every other applied value is a commented-out line with its origin: `# default`, `# user default`, `# env` or `# extracted`. Suggestions are commented-out lines marked `# suggested`, written whenever there are any; import ends by naming the file and the number of suggestions. A failed import's file also holds every missing field with an empty value. A key whose children are all commented out is commented out too, so uncommenting a value means uncommenting its ancestor lines; forgetting one gives a loud error. Uncommenting a line pins the value at the `--config` level; for an extracted IO value that is an override (R-FUNC-IMP-003). Commented lines are not input, so no fact is stated twice across import's inputs. The file is passed back with `--config`, or copied out as the porter's own file once it has settled (D-025). | MVP | T |
| R-FUNC-IMP-008 | **Interactive import** (`--interactive`, `-i`) shall ask in terminal prompts, first for the example data, then, after extracting from the code and the examples, for every field still missing and for any choice canonicalising needs (which class, which MLflow flavour, which HF task, MLflow's output form), and for field descriptions (R-FUNC-SPEC-020). It shall offer suggestions (guesses such as tensor bounds or dependency ranges) as pre-filled answers, show the current value of lists and collections for editing, and record the full resulting value as an answer. When asking for dependency ranges, it reminds the porter that ranges are claims, to keep them as tight as they can vouch for. Suggestions are never applied without a person accepting them. It needs a terminal (R-INT-002). | P3 | D |
| R-FUNC-IMP-009 | **Provenance sidecar:** import shall write `spec-provenance.yaml` into its workspace, with a `meta` block recording the ServeMI version, the importer and its version, the model reference and the revision it resolved to, the Python version and platform, the library versions extraction read, the importer's config, the evidence for an extracted licence (source, file, revision and the text read, D-051), and a UTC `generated_at` that changes only when the merged spec changes. From P3 the sidecar also records each precedence level's values under its own heading, lowest first: `defaults`, `user`, `extracted`, `env`, `config`, `flags`. The sidecar is informational: nothing in packaging or validation acts on it in the MVP; packaging only embeds it (R-BUILD-002), and packages report from it (R-OBS-002). | MVP (meta) / P3 (levels) | T |
| R-FUNC-IMP-010 | **Precedence:** `servemi import` shall build the spec with pydantic-settings from these precedence levels, lowest → highest: field defaults → user defaults (`~/.config/servemi/defaults.yaml`) → extracted values → environment variables (R-FUNC-IMP-012) → `--config <file>` (repeatable, later wins) → CLI flags derived from the spec schema. Any level may override any field, including values extracted from model code (R-FUNC-IMP-003). **Merge rule** (the same for every document ServeMI builds and for generated packages' runtime config, R-FUNC-CFG-002): a mapping, wherever it appears, means its leaf assignments, and lists are leaves, assigned whole. A mapping tagged **`!replace`** in a file replaces the subtree at its path instead (e.g. to change an output's kind). Flags (`[i]`) and env vars (`__i__`) may index an existing list element; there is no append and no negative index (a generated package's flags take no index, R-FUNC-CFG-002, MVP-D-055). In the MVP, `!replace` exists only in files. Duplicate keys in a file are an error, and so are overlapping paths within one level. `null` is a plain value, never a removal; an entry can't be removed until P3 (the porter writes their own pure-Python class instead) (D-030). | MVP | T |
| R-FUNC-IMP-011 | Only the merged spec shall be validated. Every error shall name the field path, and from P3 also the level that supplied the value (R-INT-004). From P3, when an entry fails validation because it mixes kinds (its `kind` comes from a higher level than fields of the lower level's kind), import says so, and the suggested config shows that entry with `!replace` as a `# suggested` line. | MVP / P3 (level, mixed kinds) | T |
| R-FUNC-IMP-012 | Spec fields may be set through environment variables (`SERVEMI__SPEC__<PATH>`, nested with `__`). Import shall print every spec value it took from the environment. Unknown variables fail (R-FUNC-CFG-008). | MVP | T |
| R-FUNC-IMP-013 | **The spec is generated output:** import writes `spec.yaml` under a `# generated by servemi import; edit the suggested config instead` header, with its integrity block (R-FUNC-SPEC-019), and users change a spec only through import's inputs (D-024). Hand-written specs and specs from other tools are not accepted in the MVP (❓ OPEN-004). ServeMI shall offer a standalone `spec validate` command, which reports a spec whose integrity block is missing or doesn't match, its spec checksum or a code checksum, and from P3 a spec that differs from the merge of the levels its sidecar records (stale). `servemi package` shall reject such a spec, pointing to the suggested config and a re-import. | MVP / P3 (stale) | T |
| R-FUNC-IMP-014 | **Spec workspaces:** every import shall write all its output into a new spec workspace, `specs/<spec name>/<UTC timestamp>/` (spec name: §1.3), and point `specs/<spec name>/latest` (a symlink) at it, whether it succeeded or not; only when the spec name is unknown is nothing written (R-FUNC-IMP-006). A workspace holds `code/` (R-FUNC-IMP-003), `examples/` and the bundled files, `spec.yaml` (on success only), `spec-provenance.yaml` and `suggested-config.yaml`. Packaging output goes into package runs, not workspaces (R-FUNC-PKG-020). A failed run copies no code. Import never writes into its inputs or into an older workspace. Successful workspaces are all kept; at most `import.keep_failed_workspaces` (a ServeMI setting, default 5) failed ones are kept per spec name, the oldest deleted first, and the one `latest` points to is never deleted. Import writes a `.gitignore` into `specs/` that ignores everything. Commands take explicit paths; `latest` only makes them stable (`specs/<name>/latest/spec.yaml`) (D-026). | MVP | T |
| R-FUNC-IMP-015 | **Override warnings:** when a higher precedence level overrides IO extracted from model code (R-FUNC-IMP-003), import shall give a hard warning that lists each override with its file and line and the hint to change, suppressible by an authored value in a config file. Generated packages shall warn once per load (constructor, `serve` start, `fetch`), not silenced by the import-time suppression; `/metadata` and `--version` report the overridden interface; `test` and `servemi package test` list the differences (D-027). The MVP gives no warnings. | P3 | T |
| R-FUNC-IMP-016 | Import shall warn when an inference-args field looks device-related (e.g. `gpu`, `cuda`, `use_gpu`) but is not the reserved `device`, pointing to it. The check is by name only. | P3 | T |
| R-FUNC-IMP-017 | **Import scan:** import shall read every module in the user code directory with `ast` (never importing it) and resolve each import to the directory, the standard library, a declared dependency or *unresolved*. Unresolved imports fail an automatic import (naming file and line) or become prompts. Undeclared third-party imports give `# suggested` dependency lines and are also printed as warnings with file and line, since they predict a failure at inference time. | P3 | T |
| R-FUNC-IMP-018 | Import shall accept a wider range of model signatures: loose or missing annotations become one extraction source among others, and whatever they leave missing or ambiguous becomes a gap, filled from config files or by interactive prompts, until the code maps onto the IO schema unambiguously (D-019). Until then the MVP's annotation rules (R-FUNC-IMP-019) are strict, apart from annotations that are missing or can't be read statically, which are already gaps. | P3 | T |

**Sources.** Each importer covers one model source.

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-FUNC-IMP-019 | ServeMI shall import a pure-Python model: a class following R-FUNC-SPEC-010 with a typed `predict` (pydantic, numpydantic and Pandera's `DataFrame[Schema]` annotations, D-015). Inputs are typed named arguments or one pydantic class taken as an `inputs` argument. Outputs are a pydantic class, one annotated value for a single output, or a plain `dict` whose output names and types come from the examples' expected responses or the config; if neither gives them, import fails listing the missing output fields. Import extracts the artifact names from the `artifact_paths` class and checks them against the spec's artifacts, and extracts the inference-args and parameter schemas from their pydantic classes: each field's name, type, default, description and constraints, within R-FUNC-SPEC-016's subset (a class with custom validators or types outside it is rejected, naming the field). An annotation that is missing or can't be read without running the code is a gap, filled from config files like any missing field, and an importer setting turns off reading annotations altogether, leaving only the call shape to be read (D-019). A model that takes parameters shall declare a `parameters` argument annotated with a pydantic model; any other annotation, including a plain `dict`, is rejected. Import writes the steps module that maps these shapes onto the IO schema (R-FUNC-IMP-003, D-019). From P3, `TypedDict` and dataclasses are also accepted wherever a pydantic class is (D-018). | MVP / P3 (`TypedDict`, dataclasses) | T |
| R-FUNC-IMP-020 | ServeMI shall import an MLflow model (pyfunc flavour at minimum) from a local directory or a remote URI (`models:/`, `runs:/`, a tracking server). It extracts the IO schema from the signature: `TensorSpec` → tensor kind, a named `ColSpec` → table kind with its columns and types, an unnamed single-column `ColSpec` → a python-kind list; the signature's `params` become parameters. A bare output (an unnamed `TensorSpec` or single column) is named `predictions` by default, as MLflow's scoring server does. The model's files become one artifact group and its `requirements.txt` the spec's dependencies. The steps module loads the model with `mlflow.pyfunc`, so `mlflow` is an ordinary dependency. Its `postprocess` converts what `predict` returns according to an **output form** importer setting, never a spec field: a known form (e.g. DataFrame, Series, ndarray, list of records, single value) is converted exactly, and any other return is an error naming both forms. With `unknown`, the default, it normalises whatever `predict` returns and logs a warning once per process naming the observed form and the setting to pin it with (D-023). Code that ships inside the model (`code/`, a pickled `python_model.pkl`) stays in the artifact group and is loaded by `mlflow.pyfunc` itself (D-029). Artifact URLs must be reachable without auth for now. From P2, a transient download error (HTTP 429 or 5xx, a timeout, a reset connection) is retried a few times with backoff before the source counts as failed (D-049). | MVP / P2 (retries) | T |
| R-FUNC-IMP-021 | ServeMI shall import **torchvision and timm** models by name (e.g. `servemi import timm resnet50.a1_in1k`), filling the IO schema, artifacts and metadata (including the declared licence, D-051) from the library's registry and configs, and writing their preprocessing into the steps module, built from the model's pretrained config. These are the first sources for the bulk repositories. | P2 | T |
| R-FUNC-IMP-022 | ServeMI shall import a Cog model (`cog.yaml` + predictor). | P6 | T |
| R-FUNC-IMP-023 | ServeMI shall import Hugging Face models (at least `transformers` pipelines for a defined set of tasks). The importer lists each file the model needs as its own spec artifact, with a plain `https://` URL to the Hub pinned to a commit, a checksum and a size. `fetch` downloads them like any other upstream file, with the archive's mirror as the fallback for published packages (R-FUNC-INF-014). The steps module the importer writes loads them from the local artifacts directory, never through the Hub client or the HF cache (D-049). The model card's declared licence is extracted (D-051). | P6 | T |
| R-FUNC-IMP-024 | ServeMI shall import `.onnx` models: the IO schema is extracted from the model's signature, the `.onnx` file becomes an artifact, and the steps module runs it with onnxruntime. | P6 | T |
| R-FUNC-IMP-025 | Import shall warn when the code of a pure-Python model's `__init__` opens a file by a relative or literal path, instead of taking it from `artifact_paths`, pointing to the declaration (`artifacts` in the spec and `artifact_paths` in the signature). The check reads the code with `ast`, never running it, and is a heuristic: it warns, and never fails an import. | P3 | T |
| R-FUNC-IMP-026 | The suggested config (R-FUNC-IMP-007) shall show each key once when nothing differs between its entries: an empty mapping that import only extracted (e.g. `artifacts: {}`) shall not appear as a commented line beside the same key holding a missing field or a suggestion. P3 also reviews how the file is built (merged leaves, missing fields and suggestions are three sources joined in `render`, and the tree allows several entries per key) and simplifies it where the reviewed behaviour allows. | P3 | T |
| R-FUNC-IMP-027 | Import shall find a virtual environment of the model without being told: a `.venv` or `venv` in the model's directory (MVP), or the active environment (P3; it makes the result depend on the shell it runs from, against the rule that behaviour doesn't depend on the environment). It shall say which it used, write it into the suggested config as `importer.venv`, and suggest the environment from it, by reading its files and never running it (design MVP-D-046, MVP-D-064). | MVP (model directory) / P3 (active environment) | T |
| R-FUNC-IMP-028 | The suggested config (R-FUNC-IMP-007) shall show the whole structure the spec allows: wherever a collection is empty or an optional field or key is unset it adds one commented **template** entry with every key, marked `# template` and written with `<placeholders>` that fail the field's own checks wherever it has a format (a free-text field takes one as its text); a short-form field (`shape: [3]`) gets a template line for its long form beside it; every kind of an IO field (`tensor`, `table`, `python`) has one. Each line can be uncommented on its own (design MVP-D-047, MVP-D-065). | MVP | I |
| R-FUNC-IMP-030 | The suggested config shall begin with a `# yaml-language-server: $schema=…` line, and ServeMI shall publish the JSON Schema of its config documents, so an editor can complete, explain and check the file as it is written. | P3 | I |
| R-FUNC-IMP-029 | Import shall find the IO groups (R-FUNC-SPEC-022) the spec's IO belongs to and suggest their example requests when the spec has none, so that an example outlives the import run that made it and serves every model with the same interface. A group example that a member's IO schema rejects fails that member's import, naming the group. | P2 | T |

#### 3.2.3 Packaging (R-FUNC-PKG)

All packaging output goes into package runs under `packages/` (R-FUNC-PKG-020), never into spec workspaces.

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-FUNC-PKG-001 | `servemi package` shall package a model from a complete spec plus a complete package config (R-FUNC-CFG-004), and reject either if incomplete or if its integrity block doesn't match. | MVP | T |
| R-FUNC-PKG-002 | A generated package shall depend on **one ServeMI library, the inference runtime** (`servemi-inference-runtime`, which itself needs `servemi-spec`), besides the model's own dependencies, and on no other ServeMI code at run time. The runtime holds what is the same for every model (configuration levels, the wire format and its adapters, the command-line helpers, serve sessions, artifact fetching, the example runner); what depends on the spec is rendered into the package as plain code that shows what it does and calls the runtime by name: the IO classes, the package wrapper (a plain class whose constructor and typed `predict` and `predict_batch` spell out their steps), the command line (`argparse`) and the config classes. The runtime's requirements have a lower bound and no upper one (the one exception is `servemi-spec`, which is pinned to the runtime's own version because the two are released together), so it adds as little as possible to the model's environment. Generated code shall be readable without reading ServeMI's source, and pass a pinned ruff (`format --check`, `check`) as generated; copied user code is left as written and excluded from that check (D-003, D-004). | MVP | I |
| R-FUNC-PKG-003 | Generated **source** shall be deterministic: the same spec, package config, lock file, their two provenance sidecars (copied in verbatim, R-BUILD-002) and ServeMI version give byte-identical source. "The same spec" includes every file its checksums cover (the code in its integrity block, bundled artifacts, example files); the target archive is part of the package config; a converted package's derived artifacts sit in the archive mirror by content hash (R-FUNC-PKG-014). Generation reads no file the spec does not pin, apart from the two sidecars. Assembled distributables (wheel, deb, image) need not be byte-identical. Bulk tooling regenerates and reassembles a package when the hash of those inputs changes, and republishes it, with a packaging-revision bump (R-ML-002), only when its generated-source hash, which leaves out the embedded sidecars, changes (D-037). | MVP | T |
| R-FUNC-PKG-004 | A packager may **extend** another through ordinary Python dependencies, calling its library API directly (e.g. `servemi-package-ros` → `servemi-package-deb` → `servemi-package-python`). The extending packager's package config is a **superset** of the extended one's, with no duplicated sections. | MVP | D |
| R-FUNC-PKG-005 | **Python packager:** generate an installable Python distribution with the CLI and Python API, one per spec, named after the spec name (§1.3). Its normal dependencies are the spec's ranges as plain PEP 440 specifiers (e.g. `torch>=2.4,<2.6`), never local-version pins (`+cpu`) or URLs, and its `requires-python` is the spec's Python range: the **model library** use. A **`[pinned]` extra** pins every lock entry with `==`, marked for the target Python: the **model executable** use. Neither carries an index or hashes; the accelerator build is decided by the index the installer is pointed at. The generated README gives the install commands: `pip install <pkg>` for a library and `uv tool install "<pkg>[pinned]"` (or pipx) for an executable, each with the spec's accelerator index where `environment.index` is set. It states the tested combination (Python and key versions) and that other combinations within the ranges are untested. From P3 it gives the system packages a manual install needs as one `sudo apt install …` command (R-FUNC-SPEC-008). Without the index, the package still installs and runs on the default index's build (R-FUNC-INF-013). | MVP / P3 (apt command) | T |
| R-FUNC-PKG-006 | **Conda packager:** generate a conda package covering the spec's system and Python dependencies. | P5 | T |
| R-FUNC-PKG-007 | **Debian packager:** generate a **thin** `.deb` per Ubuntu release and arch that ships no model code. On install it creates an isolated environment under `/opt/<pkg>/` (uv-managed Python at the target environment's version) and installs the Python package and its locked dependencies with uv from the lock file (hash-verified, R-FUNC-PKG-015) and a **configurable package source** (a PEP 503 index or a local wheel directory, defaulting to ServeMI's index; until that index exists in P2 the source must be set explicitly); the lock's pinned URLs already point at the accelerator index's files, so the install needs no index of its own (D-016). It writes its system defaults to `/etc/<pkg>/config.yaml` only if that file is absent (it is not a dpkg conffile), with the artifacts directory under the install root so every user shares it (R-FUNC-CFG-002). It then runs `fetch` and puts the package CLI on `PATH`. Installing needs the network; afterwards the package runs offline. Install shall be safe to re-run (failed install, upgrade), removal shall delete the environment and its artifacts, and once debs are published (P3) a deb shall only be published after its Python package is on its source. | MVP (noble, amd64) / P3 (jammy, arm64) | T |
| R-FUNC-PKG-008 | **Docker tool:** a separate tool (`servemi-docker`) shall containerise an already-assembled package (Python, deb, REST; ROS from P4) in an image: a matching base image, the package's install step, and `fetch`, weights included, with reproducible layers (fixed timestamps and compression, `COPY --link`). How images lay out artifacts, and how a model's images share one copy of its weights, is decided with ❓ OPEN-003. Install logic per kind of package is hard-coded in the tool; packagers know nothing about Docker. It has its own small config. | P3 | T |
| R-FUNC-PKG-009 | **REST packager:** generate an HTTP server package: a FastAPI app over the generated pydantic models, which depends on the model's Debian package and drives it through a serve session (R-FUNC-INF-002), with the web stack in its own environment. Its OpenAPI document is the one FastAPI derives from those models (R-INT-024). Requests are handled one at a time. | MVP | T |
| R-FUNC-PKG-010 | **ROS packager:** generate a ROS 2 package (node + interface package, R-INT-025) for **Humble and Jazzy** that depends on the model's Debian package. The node owns a serve session, so ROS and the model run in separate environments. | P4 | D |
| R-FUNC-PKG-011 | **ONNX packager:** for tensor-only models, ServeMI shall *attempt* an ONNX export at packaging time and generate a package that runs it with onnxruntime. How the exportable part of the model is identified is open (❓ OPEN-005). A failed export is reported as "ONNX package not available for this model", not as a spec error. | P4 | T |
| R-FUNC-PKG-012 | Every package shall be testable by its own `test` command (R-FUNC-INF-009), which `servemi package test` runs (R-FUNC-PKG-016). Every package shall also include a thin pytest wrapper (`tests/test_examples.py`, one test per example) as a `[test]` extra. | MVP | T |
| R-FUNC-PKG-013 | The generator shall copy the Python files of the spec's code directory (the workspace's `code/`: the user code and the steps module) into the package under a private module, rewriting imports so it runs without the original source tree, and the example files into `_examples/`. Modules are not artifacts; the spec's integrity block holds their checksums (R-FUNC-SPEC-019, D-029). Third-party libraries are normal dependencies. | MVP | T |
| R-FUNC-PKG-014 | **Conversions are packagers:** converting or optimising a model (ONNX, TensorRT…) shall happen in a packager at packaging time, never in `fetch` or at inference time. Outputs are derived artifacts (R-FUNC-INF-012). The package config pins the device they were produced for and the lock pins the library versions; on other hardware the package fails fast (R-INT-011). | P4 (ONNX) / Vision | T |
| R-FUNC-PKG-015 | **Lock file:** the lock stage of `servemi package` shall resolve the spec's dependency ranges for one target environment into a PEP 751 `pylock.toml` (exact versions, files, hashes) in the package run. The lock records a hash of its resolution inputs only (dependency ranges, target Python, accelerator index, platform, and, while ServeMI's own distributions are built from a local source tree before their release, the hash of those sources; D-035). It reuses a lock with the same hash from an earlier run under `packages/<spec name>/` and resolves only when none matches. `--lock <file>` takes a lock the user keeps (e.g. committed for CI and teams), used when its hash matches and reported stale otherwise. The lock is the only pinned artifact: the `[pinned]` extra is written from it (R-FUNC-PKG-005), and the deb, Docker images and `servemi package test` install from it with uv, hash-verified (D-035). | MVP | T |
| R-FUNC-PKG-016 | **`servemi package test`:** `servemi package test <distributable>` shall install the package into a clean environment from its lock file, run `fetch`, then run the package's own `test` (R-FUNC-PKG-012) where the hardware allows, and write `test-result.yaml`, tied to the distributable's hash, into the package run that holds it. It is a command of its own because it may run on other hardware than the one that assembled the package. A package whose device classes' hardware is missing is reported as "not tested: no <device class> hardware", never as a pass. `servemi package` does not run it; `import-and-package` and the bulk tooling always do. Publishing requires a passing result for that exact distributable (R-FUNC-REPO-005) (D-036). | MVP | T |
| R-FUNC-PKG-017 | **Deb environments are private:** a deb is a CLI and service install. Its Python environment under `/opt/<pkg>/` shall be marked externally managed (a PEP 668 `EXTERNALLY-MANAGED` file), so pip refuses to install into it and points to the Python package, and the README and deb description shall say that the supported interfaces are the CLI and serve sessions; Python library use goes through the Python package in the user's own environment. There is no import guard (D-039). | MVP | T |
| R-FUNC-PKG-018 | **`servemi import-and-package`** shall run `servemi import`, `servemi package` and `servemi package test` in one command. It takes import's arguments and `--config` files plus a packager and its `--package-config` files, so a user who has edited their config repackages in one step. It is a convenience only: the result is the same as running the commands one after another (D-045). | MVP | T |
| R-FUNC-PKG-019 | **Edge testing:** `servemi package test` shall also resolve the lowest direct dependency versions on the lowest Python in the spec's range and the highest versions on the highest Python, install each and run `test`. A failure fails the test and blocks publishing; local runs may skip it (D-035, D-036). | P2 | T |
| R-FUNC-PKG-020 | **Package runs:** `servemi package <packager> <spec>` shall run the config, lock, generate and assemble stages in order (D-045) and write all their output into a new package run, `packages/<spec name>/<packager>/<UTC timestamp>/`, pointing `packages/<spec name>/<packager>/latest` (a symlink) at it. A run holds `package-config.yaml`, `package-config-provenance.yaml`, `suggested-package-config.yaml`, `pylock.toml`, `src/`, `dist/` and, once tested, `test-result.yaml`. It never writes into its inputs or an older run. Retention follows R-FUNC-IMP-014's rule, with its own setting. Packaging writes a `.gitignore` into `packages/` that ignores everything. The package config's provenance sidecar records the spec's name and hash (D-026). | MVP | T |

#### 3.2.4 Inference (R-FUNC-INF)

Runtime config is read at `fetch` and `test` time too, not only at inference.

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-FUNC-INF-001 | The generated CLI shall run a single prediction, or a batch with `--batch`, from a JSON request and print a JSON response (R-INT-020). | MVP | T |
| R-FUNC-INF-002 | **Serve session:** packages shall provide `serve --stdio`: one process loads the model once, then answers a stream of framed, codec-encoded requests on stdin/stdout until stdin closes. Each request frame says whether it holds one item or a batch. The caller owns the process; there is no background server, socket, timeout or sharing. | MVP | T |
| R-FUNC-INF-003 | Several serve sessions (different models, or one model with different runtime config) shall run at the same time without interfering. | MVP | T |
| R-FUNC-INF-004 | Inputs shall be validated against the IO schema before reaching the model, and invalid input shall produce a structured error naming the field (R-INT-004, R-INT-021). | MVP | T |
| R-FUNC-INF-005 | The CLI, the Python API, REST and serve sessions shall accept both single items and batches, through separate calls (R-FUNC-SPEC-007). | MVP | T |
| R-FUNC-INF-006 | The wire format shall be chosen through a swappable codec. JSON is the default. | MVP (JSON) / P4 (binary) | T |
| R-FUNC-INF-007 | Packages shall provide an explicit `fetch` command that downloads and verifies all artifacts, usable at install time and in images. Packages shall **never** download anything at inference time; missing or unverified artifacts fail fast and point to `fetch`. | MVP | T |
| R-FUNC-INF-008 | Fetched artifacts shall live in a configurable directory, by default `$XDG_CACHE_HOME/<pkg>/<version>/` (usually `~/.cache/<pkg>/<version>/`), set per package (`<PREFIX>__ARTIFACTS_DIR`, `--artifacts-dir`, or a config file, which a deb uses: R-FUNC-PKG-007). Each package has its own directory, next to its `~/.config/<pkg>/`; ServeMI's own directories hold only ServeMI's files. Artifacts are found by name. `fetch`, `test` and `predict` resolve the same location. | MVP | T |
| R-FUNC-INF-009 | Packages shall provide a `test` command, separate from `fetch`, that loads the model and runs the spec's examples (R-FUNC-SPEC-012), reporting pass/fail per example. On an output mismatch it shall show expected and actual values, and print the observed output schema as a `# suggested` config snippet (R-FUNC-IMP-007), to paste into a config file before re-importing and re-packaging, or to fix the model code by. | MVP | T |
| R-FUNC-INF-010 | The generated CLI shall be a thin wrapper over the generated Python library: it builds the package wrapper from the same config levels as `from_env`, plus its flags (R-INT-022), decodes the request into `Inputs` and `Params`, and calls `predict` or `predict_batch`, so the CLI and the Python API share one code path. Every option that sets a value maps to a config field; action and I/O options (`--input-json`, `--input-file`, `--config`, `--stdio`, `--batch`, `--version`, `--artifact`) don't. | MVP | I |
| R-FUNC-INF-011 | `fetch` shall accept local replacements (`--artifact <name>=<path>`), checksum-verified like downloads. If no source yields a file that matches its checksum and no replacement is given, `fetch` shall fail naming the artifact, every source it tried and the expected checksum. Moving on to a later source is always logged; there are no silent fallbacks. | MVP | T |
| R-FUNC-INF-012 | **Derived artifacts:** artifacts made at packaging time (e.g. ONNX exports, R-FUNC-PKG-014) shall be written straight into the target archive's mirror and listed in the package's artifact manifest with the mirror as their only source, a checksum and a size, never in the spec. `fetch` fetches and verifies them like any artifact. | P4 | T |
| R-FUNC-INF-013 | **Install check:** `fetch` and the package wrapper's constructor shall warn (not fail) when the installed accelerator build does not match the spec's device classes (e.g. CUDA torch under a `cpu`-only spec), or when related accelerator builds are inconsistent (e.g. CPU torch with CUDA torchvision). | MVP | T |
| R-FUNC-INF-014 | **Artifact sources:** the package's artifact manifest shall list each fetched artifact's sources in order: its upstream URL from the spec, if it has one, then the target archive's mirror (`artifacts/sha256/<hash>`, R-FUNC-REPO-006). The mirror URL is fixed at generation from the package config's target archive; publishing to another archive means regenerating. Bundled artifacts have no sources: they are listed with checksum and package path, and verified when used. A runtime setting, `artifact_sources`, lets users and administrators put their own sources first (an internal mirror, an air-gapped copy). `fetch` tries the sources in order, verifies each download against the checksum and stops at the first that verifies. `https://` and `file://` sources are supported, and loopback `http://` for development (R-FUNC-SPEC-009); other schemes fail clearly as not implemented (D-049). From P2, a transient download error (HTTP 429 or 5xx, a timeout, a reset connection) is retried a few times with backoff before the source counts as failed (D-049). | MVP / P2 (retries) | T |

#### 3.2.5 Repositories (R-FUNC-REPO)

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-FUNC-REPO-001 | ServeMI shall provide tooling to package a library of models in bulk from a list of model references plus user defaults or config files. | P2 | D |
| R-FUNC-REPO-002 | The bulk tooling shall package, test (R-FUNC-PKG-016) and publish each model to the configured repositories. Only packages that passed `test` are published: "not tested" blocks publishing like a failure. It reports which models failed and which were not tested. | P2 | D |
| R-FUNC-REPO-003 | Every package published to a ServeMI-run repository (Python index, apt repository), every artifact uploaded to its mirror and every image pushed to ServeMI's Docker Hub organisation shall first pass a **manual licence review by the repository maintainer**, which also confirms that the model's artifacts may be redistributed. The review shows each model's licence with its evidence from the provenance sidecar (R-FUNC-IMP-009) and its artifact sources. A licence the source declares is extracted; one only guessed from free text is a suggestion (D-051). Bulk tooling only publishes models marked as reviewed. Packages users generate locally are their own responsibility. | P2 | I |
| R-FUNC-REPO-004 | Python packages shall be published to a ServeMI-run static **PEP 503 index**, not PyPI, one package name per spec (e.g. `servemi-model-resnet50-imagenet` for a CPU spec, `servemi-model-resnet50-imagenet-cu124` for a CUDA one). Debian packages shall be published to a ServeMI-run, GPG-signed **static apt repository** next to it (P3). Every model shall also be published as Docker images, weights included, on Docker Hub (P3, R-FUNC-PKG-008, D-041); how they share weights is open (❓ OPEN-003). Bulk grouping (images, model cards) is by `metadata.name`. Hosting for conda is decided in its phase. | P2 / P3 (apt, images) | I |
| R-FUNC-REPO-005 | **`servemi-archive`:** a separate tool (not a `servemi` subcommand) shall publish packages and artifacts into an archive: a static directory layout with a PEP 503 index (`simple/`), an apt repository (`apt/`) and an artifact mirror (`artifacts/sha256/<hash>`), where each artifact is stored once however many packages use it. The layout is also a library that `servemi` uses to write derived artifacts (R-FUNC-INF-012). It refuses to publish a distributable without a passing test result for that exact hash (R-FUNC-PKG-016). Packages reach a local archive through `file://` URLs, and the tool shall support one opinionated HTTP server for it. The same layout serves a later hosted archive (❓ OPEN-002). It may be rough in the MVP (e.g. an unsigned local apt repository), as set in the MVP requirements document (D-050). | MVP | D |
| R-FUNC-REPO-006 | Publishing a package shall copy each of its upstream artifacts into the archive's mirror, keyed by hash, which the package's artifact manifest lists after the upstream source (R-FUNC-INF-014). Derived artifacts are already there (R-FUNC-INF-012). ❓ OPEN-002 | MVP (local) / P2 (hosted) | T |
| R-FUNC-REPO-007 | **Verified ranges:** for a short curated list of key ML libraries (e.g. torch, numpy, transformers), the bulk tooling shall search each model's working range downward from its locked version and across the spec's Python range, running the model's examples with the lowest resolution (uv's `--resolution lowest-direct`), capped per library, and write the ranges that pass into the model's config file. Other libraries get the version the source states, or the locked one, as the floor, up to the next major. This is bulk tooling only, not a ServeMI or `servemi package` feature (D-035). | P2 | T |

#### 3.2.6 Configuration (R-FUNC-CFG)

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-FUNC-CFG-001 | ServeMI and generated packages shall define every configurable setting, with its default, in one documented place. | MVP | I |
| R-FUNC-CFG-002 | Every setting of ServeMI and of generated packages shall be configurable with pydantic-settings in one precedence order (lowest → highest): defaults → config files read automatically → environment variables → `--config <file>` (repeatable, later wins) → CLI flags derived from the config, merged by R-FUNC-IMP-010's merge rule. A generated package reads `/etc/<pkg>/config.yaml`, then `~/.config/<pkg>/config.yaml`. ServeMI reads `~/.config/servemi/config.yaml` and, for import, `~/.config/servemi/defaults.yaml` (no `/etc`); it keeps caches in `~/.cache/servemi/` and the local file archive in `$XDG_DATA_HOME/servemi/archive/` (usually `~/.local/share/servemi/archive/`). Both honour the XDG variables. Env vars are `<PREFIX>__<SETTING>`, nested with `__`: ServeMI's prefix is `SERVEMI`. A package's prefix is derived from `metadata.name`, uppercased with every run of non-alphanumeric characters turned into one `_` (`knn-model-v2` → `KNN_MODEL_V2`, giving `KNN_MODEL_V2__DEVICE`), so a prefix never contains `__`; it can be changed in the package config, under the same rule (D-030, D-031). A generated package's flags are written out in the package and set a list whole: they don't index a list element as R-FUNC-IMP-010 allows ServeMI's flags to (D-030, MVP-D-055). | MVP | T |
| R-FUNC-CFG-003 | ServeMI shall keep **four** configuration scopes separate (placement follows CON-9): (1) the **spec**: what the model *is* (IO, model code, inference args, artifacts, examples, metadata, its environment and *compatible* ranges); (2) the **package config**: how one package is produced (packager, name and version, env prefix, the *target* environment it selects, the target archive, packager-specific options); (3) **runtime config**: how an installed package behaves (device, codec, artifact directory and sources, logging, inference args, validated against the spec); (4) **request parameters**: per call. | MVP | T |
| R-FUNC-CFG-004 | **The package config is generated output,** like the spec. The user writes input files, passed with `--package-config` (separate from import's `--config`). The config stage of `servemi package` resolves them through the precedence levels (R-FUNC-CFG-006) and writes, into the package run (R-FUNC-PKG-020), a complete `package-config.yaml` with an integrity block, `suggested-package-config.yaml` (always: commented defaults, suggestions and `# config:` references, as R-FUNC-IMP-007) and `package-config-provenance.yaml`. It never writes into an input. Hand edits and incomplete package configs are rejected. | MVP | T |
| R-FUNC-CFG-005 | The package config shall never override spec fields. It only selects from ranges and sets the spec declares (e.g. the target Python from the spec's range), through a dedicated spec-schema field type (e.g. `Choice`), and each selection is validated against the spec. A package that needs a different model definition needs a different spec (D-002). | MVP | T |
| R-FUNC-CFG-006 | `servemi package` shall build the package config the same way `servemi import` builds the spec (R-FUNC-IMP-010): field defaults → environment variables (`SERVEMI__PACKAGE__<PATH>`) → `--package-config` files → flags. Its provenance sidecar, built by the same library function as the spec's, holds `meta` in the MVP and from P3 each level's values. Every package embeds it (R-BUILD-002). | MVP / P3 (levels) | T |
| R-FUNC-CFG-007 | On first run, ServeMI and every generated package shall write their user config file if it is missing (`~/.config/<pkg>/config.yaml`; for ServeMI also `defaults.yaml`): every setting with its default and its env var name, commented out in the suggested-config style. They skip this quietly when the home directory is missing or read-only. | P3 | T |
| R-FUNC-CFG-008 | **Unknown env vars fail:** any environment variable under ServeMI's prefix or a package's (`SERVEMI__…`, `<PREFIX>__…`) that matches no config field shall be an error, in import, in every ServeMI command and in generated packages at runtime, like an unknown flag. The error names the field it was renamed to in the last major release, if any. An advanced setting, `env.reject_unknown` (default `true`, hidden from `--help`, settable through the usual levels including its own env var), turns this into a warning (D-032). | MVP | T |

### 3.3 Quality of Service

#### 3.3.1 Performance (R-PERF)

Performance is deliberately not a priority (CON-3). There are only guard-rails:

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-PERF-001 | A request through a serve session should add no more than **50 ms** over calling `predict` directly in Python, for a trivial model with the JSON codec. | MVP | T |
| R-PERF-002 | The generated runtime shall not copy tensor data more than necessary between decoding and the model call. | P4 | A |

#### 3.3.2 Security (R-SEC)

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-SEC-001 | Artifacts shall be checked against their checksums before loading. | MVP | T |
| R-SEC-002 | Loading a spec shall not execute arbitrary code. Referenced code runs only when a model is imported, loaded or packaged, and the docs shall say so. | MVP | I |
| R-SEC-003 | The REST package shall bind to `127.0.0.1` by default and has **no authentication**. Exposing it further is the user's responsibility, and the generated README shall say so. | MVP | T |
| R-SEC-004 | ServeMI should warn when an artifact uses a format that runs code when loaded (e.g. pickle), and prefer safe formats (safetensors) when extracting or suggesting artifacts. | P3 | T |

#### 3.3.3 Reliability (R-REL)

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-REL-001 | If a serve session crashes, the caller shall get a clear error (closed stream plus a documented exit code), and nothing shall persist that blocks a new session. | MVP | T |
| R-REL-002 | Packages shall fail fast, with a clear error, when artifacts are missing or corrupted, or dependencies are missing. | MVP | T |
| R-REL-003 | After `fetch`, a package shall load and predict with no network access (CON-7). | MVP | T |
| R-REL-004 | A serve session's protocol stream shall be immune to output from user code and libraries (stray stdout goes to stderr). The generated client shall always drain stderr, and the session shall exit if its parent dies, even mid-request. | MVP | T |

#### 3.3.4 Availability

N/A: ServeMI is aimed at prototyping, with no uptime goals. The REST package gives a health endpoint only (R-INT-024).

#### 3.3.5 Observability (R-OBS)

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-OBS-001 | Packages shall log to stderr, with configurable levels and an optional JSON log format. | MVP | T |
| R-OBS-002 | Packages shall report their own version, the spec schema version and `metadata.version`, the ServeMI version and the model metadata, and from their provenance sidecars the importer and the model revision (`--version`, `/metadata`). | MVP | T |
| R-OBS-003 | Packages should record at debug level the model's load time once per process, and the decode, validate, predict and encode times of each request. | P3 | T |

### 3.4 Compliance (R-COMP)

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-COMP-001 | ServeMI's source is MIT-licensed (CON-2), except the templates and the files that are written into generated packages: those are licensed **MIT-0** in the repository (SPDX `MIT-0` headers, enforced by a CI check), and contributions to them are accepted under MIT-0 ([CONTRIBUTING.md](../CONTRIBUTING.md)). Everything ServeMI writes into a generated package is therefore MIT-0, which needs no notice, so the whole package can carry the model's licence alone (R-COMP-002); the inference runtime is an ordinary MIT-licensed dependency with its own licence file. | MVP | I |
| R-COMP-002 | A package's licence shall be the one declared in the spec (normally the model's), applied to the whole package. | MVP | I |
| R-COMP-003 | Packages shall include the model's attribution and citation, from the spec, in the model card. | MVP | I |

### 3.5 Design and Implementation

#### 3.5.1 Installation (R-INST)

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-INST-001 | ServeMI shall be installable with `pip install servemi-cli` (or `uv tool install` / `pipx`), bringing the `servemi` CLI, import and the pure-Python importer (PyPI refuses the bare name `servemi` as too close to an existing project's, D-065). Each packager and each other importer is a separate distribution, all in one repository and released together. | MVP | D |
| R-INST-002 | Python packages shall install with a single install command (R-FUNC-PKG-005) plus a single `fetch`, with no other manual steps. uv and pip both work. Without the accelerator index the installer takes the default index's build (usually just a larger download), which R-FUNC-INF-013 warns about. | MVP | D |

#### 3.5.2 Build and Delivery (R-BUILD)

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-BUILD-001 | ServeMI releases shall be built and published from CI on tagged commits. The one exception is 0.1.0, uploaded by hand to create the PyPI projects, which PyPI's pending trusted publishers can't do for several projects from one workflow (D-065). | MVP | I |
| R-BUILD-002 | Packages shall record the ServeMI version and the hashes of the spec, the package config and the lock file that produced them, and embed all three documents plus both provenance sidecars (R-FUNC-IMP-009, R-FUNC-CFG-006). | MVP | T |

#### 3.5.3 Distribution

N/A for ServeMI itself. Distributing models is covered by R-FUNC-REPO.

#### 3.5.4 Maintainability (R-MAINT)

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-MAINT-001 | ServeMI shall have automated tests, including end-to-end tests that package, install and run a reference model for every packager. | MVP | I |
| R-MAINT-002 | Public interfaces (spec schema, generated CLI/API) shall be documented with examples. | MVP | I |
| R-MAINT-003 | Every code snippet in the user documentation (not the requirements and design documents, whose examples are illustrative) shall run in CI, with hidden setup blocks where a snippet needs context (e.g. Sybil's invisible code blocks, like rustdoc's hidden lines). | MVP | T |
| R-MAINT-004 | The spec schema's reference documentation shall be generated from its pydantic models: every field with its type, constraints, default and description. The hand-written docs (R-MAINT-002) link to it rather than repeat it (D-057). | P3 | I |
| R-MAINT-005 | The user documentation shall explain the environment's `index` field (the accelerator package index, R-FUNC-SPEC-008) well: what it is for, when import sets it and when a user must, an example for a CPU-only and a CUDA build of the same model (D-016), and how it relates to `environment.name` and the dependency ranges. | P3 | I |

#### 3.5.5 Reusability (R-REUSE)

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-REUSE-001 | The spec schema, the validator, JSON (de)serialisation and the integrity check shall be usable as a library (`servemi-spec`), without the CLI or any packagers. Independent packagers build on it (D-006). | MVP | D |
| R-REUSE-002 | Codecs shall be usable independently of a generated package (they are modules of `servemi-inference-runtime`, MVP-D-050). | P3 | D |

#### 3.5.6 Portability (R-PORT)

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-PORT-001 | ServeMI and packages shall support Linux on x86_64 and arm64, tested in CI on both (CON-8). | MVP (x86_64) / P3 (arm64) | T |
| R-PORT-002 | ServeMI shall support the Python versions that are not end-of-life at release time. A package's Python and dependency ranges are the spec's, and are claims: the tested combination is the lock's, installed through the `[pinned]` extra (R-FUNC-PKG-005). From P2 the range edges are tested too (R-FUNC-PKG-019), and published packages carry verified ranges for the key libraries (R-FUNC-REPO-007). | MVP / P2 (edges, verified ranges) | T |

#### 3.5.7 Cost (R-COST)

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-COST-001 | Development and repository hosting should use free tiers first (GitHub Actions; GitHub Pages or a similar free static host for the indexes; Docker Hub for images). Cheap object storage is acceptable for the archive mirror (e.g. one with zero egress fees) (D-049). | MVP | A |

#### 3.5.8 Deadline

N/A: personal project, no deadlines. Phases (§2.6) set the order, not dates.

#### 3.5.9 Proof of Concept (R-POC)

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-POC-001 | Before the MVP is committed to, a POC shall show a `serve --stdio` session working: one load, many codec-encoded requests, a clean exit on EOF, driven by a client in a **different Python environment**. | MVP | D |
| R-POC-002 | Before the MVP is committed to, a POC shall show code generation into a readable, working Python package from a spec written by hand for the POC. (The POC predates the integrity rule, R-FUNC-SPEC-019.) | MVP | D |

#### 3.5.10 Change Management (R-CM)

| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-CM-001 | ServeMI shall follow semantic versioning. The spec schema version equals ServeMI's major version (R-FUNC-SPEC-003). | MVP | I |
| R-CM-002 | From P6, every major release that changes field paths shall come with **config migration** from the previous major: `servemi migrate <workspace or config file>…` rewrites config files (suggested configs, the user's own copies, `defaults.yaml`, package config inputs) into `migrated-config.yaml`, never into the old workspace (output path settable, default the current directory). Given a workspace, it migrates its suggested config and lists the `# config:` files it references that still need migrating. The porter then re-imports with the migrated file, which makes a new workspace with a fresh integrity block. Specs themselves are never migrated. Before P6, users fix their config files by hand, helped by errors that name the renamed field (D-032). | P6 | T |
| R-CM-003 | Each release shall have a changelog. | MVP | I |

### 3.6 AI/ML

ServeMI is not an ML system. It packages other people's models, so this section is mostly about what the spec must *capture*.

#### 3.6.1 Model Specification
Covered by R-FUNC-SPEC. ServeMI makes no claims about model accuracy; spec examples (R-FUNC-SPEC-012) check package behaviour, not model quality.

#### 3.6.2 Data Management
N/A: ServeMI neither trains models nor stores user data. Request data is not kept beyond the call, unless debug logging is on.

#### 3.6.3 Guardrails
N/A beyond validating inputs against the schema (R-FUNC-INF-004). Output filtering is the model's responsibility.

#### 3.6.4 Ethics (R-ML)
| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-ML-001 | Packages shall include a model card (intended use, limitations, licence, source), taken from the spec or the upstream source. In the MVP it is a README section carrying at least the attribution (R-COMP-003); the full card comes with the bulk repositories. | MVP (README card, attribution) / P2 (full card) | I |

#### 3.6.5 Human-in-the-Loop
N/A: ServeMI does not make decisions.

#### 3.6.6 Model Lifecycle and Operations (R-ML)
| ID | Statement | Phase | Verify |
|----|-----------|-------|--------|
| R-ML-002 | Package versions shall encode both the model version and the packaging revision, so the same model can be republished. | P2 | I |

## 4. Verification

| Area | Primary method | Notes |
|------|----------------|-------|
| Spec (R-FUNC-SPEC) | Unit + property tests | Valid/invalid spec corpus; round-trip serialisation (YAML files, JSON through the library); integrity checks pass on comment or whitespace changes and fail on value changes. |
| Import (R-FUNC-IMP) | Integration + unit tests | One reference model per source. Precedence and the merge rule: nested mappings merge by leaf, lists are assigned whole, `!replace` replaces a subtree (e.g. a kind change), list indexes through flags and env, duplicate keys and overlapping paths are errors. Extractors that disagree fail. Every import makes a workspace and moves `latest` (except when the spec name is unknown); failed workspaces are pruned; inputs are never written. Every suggested config has its origin markers and `# suggested` lines, and no fact is stated twice across import's inputs. Automatic failure lists every gap. Overrides reach the user's class through the steps module, unchanged apart from the shape. Hand-edited specs and code are rejected by `spec validate` and `package`. Applied defaults are logged. |
| Packaging (R-FUNC-PKG) | End-to-end tests | `servemi package` (config → lock → generate → assemble into a new package run) → `servemi package test` (install from the lock in a clean env → `fetch` → `test` and the pytest wrapper). Source determinism checked by generating twice and diffing; output must pass the pinned ruff checks; a matching lock is reused; a stale `--lock` is reported; runs never overwrite earlier ones; publishing is refused without a passing test result. |
| Inference (R-FUNC-INF) | Integration tests | Serve-session lifecycle (load once, many requests, single and batch frames, EOF exit, crash reporting) and concurrent sessions; `fetch` source order, checksum and local-override paths; offline run after `fetch` (R-REL-003). |
| Config (R-FUNC-CFG) | Unit + integration tests | Precedence (defaults → system file → user file → env → `--config` → flags) and the shared merge rule; unknown env vars fail (and warn with `env.reject_unknown: false`); package-config completeness and integrity; selections validated against the spec. |
| QoS (PERF/SEC/REL/OBS) | Tests + inspection | Serve-session overhead benchmark against R-PERF-001. |
| Repositories (R-FUNC-REPO) | Demonstration | Bulk run on a small model list; publishing into a local `servemi-archive`. |
| Interfaces (R-INT) | Tests + demonstration | CLI error messages, exit codes, wire-format round trips and REST endpoints by test; interactive prompts and the ROS service by demonstration. |
| Compliance (R-COMP) | Inspection | Licence and attribution files of a generated package; SPDX headers of the copied files. |
| Design and implementation (INST/BUILD/MAINT/REUSE/PORT/COST/POC/CM) | Inspection + demonstration | Install paths and the POCs by demonstration; CI on each supported platform and Python version (R-PORT); doc snippets run in CI (R-MAINT-003). |
| AI/ML (R-ML) | Inspection | Model cards and version strings of published packages. |

The per-requirement traceability matrix is added in each phase's requirements document, once requirements have acceptance criteria.

## 5. Appendixes

### Appendix A: Open Questions

| ID | Question | Affects |
|----|----------|---------|
| OPEN-001 | **After the P2 bulk run:** numbers for the success criteria (*N* models, *X* minutes). | §1.2 |
| OPEN-002 | **P2, first:** the production host for the archive and its mirror (local for now, D-050), and its size limits and retention. | R-FUNC-REPO-005, R-FUNC-REPO-006 |
| OPEN-003 | **P3 (Docker packaging):** how images lay out artifacts, and how all of a model's images (Python/deb, REST, ROS, every environment) share one copy of its weights on disk as well as in the registry. Leaning: weights as a separate data-only image mounted at run time, with kinds branching above the weights as the fallback. If per-image layers win: artifacts found by name first, then in read-only content-addressed stores (an `artifact_stores` runtime setting, `<store>/sha256/<hash>`, verified; images set `/artifacts`) (D-041). | R-FUNC-PKG-008, R-FUNC-REPO-004, R-FUNC-INF-008 |
| OPEN-004 | **P3:** whether to support hand-edited or hand-written specs at all, and how (D-024). | R-FUNC-IMP-013, R-FUNC-SPEC-019 |
| OPEN-005 | **P4 (ONNX packager):** how the exportable part of the model is identified. Leaning: an optional export hook (e.g. `onnx_module() -> (torch.nn.Module, example_inputs)`) on the user's class or in the steps module importers write, framework-specific (D-043). | R-FUNC-PKG-011 |
| OPEN-006 | **P2 (IO groups):** how a spec's membership is decided: computed from its IO (nothing to go stale, but two models with the same schema and a different meaning, such as 10 logits for digits and for clothing, land in one group), listed in the group (deliberate, but stale when a member's IO changes on re-import), or computed with a confirmation for groups that promise one meaning. Whether members must match a group exactly, or may extend it with optional parameters (with defaults) and extra outputs, so that any call written for the group works on every member. What interface a generated Python package offers for its groups: none beyond identical generated classes (REST and the CLI are interchangeable as they are), a `typing.Protocol` per group in each package, or a generated interface distribution whose classes every member's wrapper uses (one `Inputs` class across models, but a package would then depend on its groups as well as its spec, R-FUNC-PKG-002). How a group is created, named and versioned. Leaning: exact match and computed membership first; no shared distribution (D-061). | R-FUNC-SPEC-022, R-FUNC-IMP-029, R-FUNC-PKG-002 |
