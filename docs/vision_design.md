# Software Design Description
## For ServeMI — Vision

Version 0.15  
Prepared by Jason Jooste  
Personal open-source project  
2026-12-07

> **Status:** Vision baseline. This document is deliberately light: it fixes the general structure, the design principles and the decisions behind them. Field names, file layouts, module names and messages shown here are illustrative; each phase's design document fixes them ([CONTRIBUTING.md](../CONTRIBUTING.md#phase-documents)). Open questions are in the [SRS appendix](vision_requirements.md#appendix-a-open-questions).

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
  * [2.3 Design Principles](#23-design-principles)
* [3. Design Views](#3-design-views)
* [4. Decisions](#4-decisions)
* [5. Appendixes](#5-appendixes)
<!-- TOC -->

## Revision History

| Name | Date | Reason For Changes | Version |
|------|------|--------------------|---------|
| Jason Jooste | 2026-11-26 | Baseline. | 0.1 |
| Jason Jooste | 2026-11-26 | Revised in the MVP phase: D-019 (unreadable annotations are gaps; extraction can be turned off), D-049 (loopback `http://` sources), D-030 (ServeMI's level loader is the settings source), D-012 (keywords pydantic's export needs), V-002 (the YAML runtime file lives in `servemi-spec`); D-059 added (spec version `"0"` during 0.x); V-002 also lets a packager carry its own runtime files; V-006 and D-028 no longer say the pipeline is generated (the MVP makes it a runtime file); D-007, D-036 and D-058 revised (runtime file placement, "not tested" reasons, which doc snippets run); D-015 revised (Pandera with no fallback). | 0.2 |
| Jason Jooste | 2026-11-27 | Revised in the MVP phase: D-030 (the merge rule departs from `deep_update` in one case: a key, or an empty mapping, below a lower level's value that isn't a mapping fails; a mapping on a variable or flag means its leaves; settings flags are parsed and listed by ServeMI itself); V-002 (the runtime file also holds the level loader and the scope table). | 0.3 |
| Jason Jooste | 2026-11-27 | Revised in the MVP phase: D-060 (call examples are on the callables). | 0.4 |
| Jason Jooste | 2026-11-28 | Revised in the MVP phase: D-005 (generated packages don't depend on numpydantic; MVP-D-049). | 0.5 |
| Jason Jooste | 2026-11-28 | Revised in the MVP phase: D-003, D-004, D-007, D-008 and the vocabulary, design principle 2, V-006 and the distribution table (a generated package imports one runtime library, `servemi-inference-runtime`; MVP-D-050). | 0.6 |
| Jason Jooste | 2026-12-01 | Added in the MVP phase, for P2: D-061 (IO groups are kept outside the spec). | 0.7 |
| Jason Jooste | 2026-12-01 | Revised in the MVP phase: D-035 (ServeMI's own distributions built from a local source tree add a lock input; MVP-D-053); D-050 (the hosted index and mirror come first in P2). | 0.8 |
| Jason Jooste | 2026-12-02 | Revised in the MVP phase: design principles 2 and 5, D-003, D-016, D-030, D-048, V-002, V-006, the vocabulary and the spec example (generated packages write out their steps and command line, with the same names in every package; model consumers need no pydantic-settings knowledge; MVP-D-054–056). | 0.9 |
| Jason Jooste | 2026-12-02 | Added in the MVP phase: design principle 13 and D-062 (the spec defines the runtime's behaviour: one casting rule). Revised: V-003, D-005 and D-047 (numpydantic's round-trip form for tensors, implemented by ServeMI's codec; no numpydantic in generated packages; MVP-D-057). | 0.10 |
| Jason Jooste | 2026-12-03 | Revised in the MVP phase: D-003, D-019, D-023, D-030, design principles 5 and 7, V-004 and V-006 ("config" for what was called "settings"; only pydantic-settings' own names keep the word; MVP-D-058). | 0.11 |
| Jason Jooste | 2026-12-03 | Added in the MVP phase: design principle 14 and D-063 (every name a package derives from its package name is prefixed `servemi-model-`; MVP-D-059). | 0.12 |
| Jason Jooste | 2026-12-03 | Added in the MVP phase: D-064 (each importer and packager is a command named after its distribution; `servemi import <importer>` and `servemi package <packager>` dispatch to them; MVP-D-060). Revised: D-045 and the commands overview. | 0.13 |
| Jason Jooste | 2026-12-03 | Revised in the MVP phase: D-049 (transient download errors are retried, in P2); D-016 (the deb installs the accelerator builds through the lock's URLs, passing no index); D-062 (under `safe` a bool never becomes a number). | 0.14 |
| Jason Jooste | 2026-12-07 | Added in the MVP phase: D-065 (ServeMI's CLI distribution is `servemi-cli`; MVP-D-070). Revised: V-002, D-007, D-064. | 0.15 |

## 1. Introduction

### 1.1 Document Purpose

This SDD describes **how** ServeMI will be built, at the vision level: the major components and how they fit together, the design principles every part follows, and the decisions behind them. It is written for the author and future contributors. It is the parent document of each phase's design document, which fixes the details for that phase ([CONTRIBUTING.md](../CONTRIBUTING.md#phase-documents)).

### 1.2 Subject Scope

The scope matches the vision SRS (§1.2): the spec, import with its importers, packagers, codecs, the archive and the runtime of generated packages. The bulk-repository tooling appears only at context level.

### 1.3 Definitions, Acronyms, and Abbreviations

This document uses the [SRS glossary](vision_requirements.md#13-definitions-acronyms-and-abbreviations), plus:

| Term | Definition |
|------|------------|
| MADR | Markdown Architectural Decision Records, the style of §4. |
| ServeMI developer | Whoever works on ServeMI itself: the author and future contributors. Not an SRS user class; compare *repository maintainer* (SRS §2.4). |
| Inference runtime | `servemi-inference-runtime`: the library every generated Python package imports at run time (serve loop, artifact fetching, config loading, the wire adapters, the command-line helpers the package's own `cli.py` calls, codecs; D-003). |
| Template | A Jinja source file with placeholders, rendered with spec values into a spec-dependent generated file (D-004). |

### 1.4 References

| Reference | Type | Location |
|-----------|------|----------|
| Vision SRS | Normative | [`vision_requirements.md`](vision_requirements.md) |
| MSDD template (jam01) | Informative | [`des_req_templates/SDD-Template`](des_req_templates/SDD-Template) |
| MADR | Informative | <https://adr.github.io/madr/> |
| Language Server Protocol (stdio transport), `git cat-file --batch` | Informative (prior art for D-046) | — |

### 1.5 Document Overview

Section 2 lists stakeholder concerns, the viewpoints used and the design principles. Section 3 holds the design views (`V-NNN`), each tagged with the SRS requirement IDs it implements. Section 4 records the decisions (`D-NNN`, MADR-style), grouped by topic: context, the options seriously considered, the outcome and when to revisit it. Every decision is accepted.

## 2. Design Overview

### 2.1 Stakeholder Concerns

| Stakeholder | Concerns | Addressed by |
|-------------|----------|--------------|
| Model porter / author | Getting from model to complete spec with little effort; clear errors; a stable place to change things | V-003, V-005, D-019, D-022, D-025, D-026 |
| Model consumer | A simple, predictable CLI/API; fast repeated calls; a package that installs | V-006, V-007, D-035, D-046, D-048 |
| Independent packager author | A complete, documented spec, usable as a library without ServeMI internals | V-003, D-006 |
| Repository maintainer | Automatable, reproducible packaging; nothing published untested; licences easy to review | V-005, D-035, D-036, D-037, D-051 |
| ServeMI developer | Readable generated code; testability; scope that fits one person; documents that development sticks to | V-002, V-008, D-003, D-004, D-058 |
| Reader of generated code | Understanding the serving logic without reading ServeMI | D-003, D-004 |

### 2.2 Selected Viewpoints

| Viewpoint | Used? | Why |
|-----------|-------|-----|
| Context | ✅ | ServeMI's boundaries against model sources, users and packages (V-001). |
| Composition | ✅ | Distributions and components (V-002, V-006). |
| Logical | ✅ | Core abstractions: Importer, Packager, Codec, and the steps module importers write (V-004). |
| Information | ✅ | The spec, the package config, spec workspaces and package runs (V-003, V-005). |
| Interaction | ✅ | The import and packaging commands (V-005). |
| State dynamics, Concurrency | ✅ | The serve-session lifecycle; independent sessions (V-007). |
| Deployment | ✅ | How packagers and packages layer on one another (V-008). |
| Interface | ✅ | Only through V-003 and V-004; the public interfaces are the spec schema, the wire format and the generated CLI/API (D-006). |
| Patterns | ✅ | Code generation (D-004), covered by principles rather than a view. |
| Physical | ❌ N/A | No owned infrastructure. |
| Structure, Dependency, Algorithm, Resources | ❌ Deferred | Too fine-grained for the vision; the phase design documents cover them. The spec has no resource minimums. |

### 2.3 Design Principles

Every part of ServeMI follows these. A branch design that needs to break one changes the vision first ([CONTRIBUTING.md](../CONTRIBUTING.md#keeping-documents-aligned)).

1. **The spec is the single, complete source of truth.** Packagers need nothing else about the model and apply no defaults of their own. Everything specific to one package is a package-config selection from what the spec declares (D-001, D-002).
2. **Generate readable code on one small runtime; clarity over abstraction.** A generated package depends on its model's own dependencies and one ServeMI library, `servemi-inference-runtime` (and the `servemi-spec` it needs), with broad version ranges. What depends on the spec is rendered into the package as plain Python that shows what it does: the wrapper's steps (check the artifacts, load, preprocess, call, postprocess) and the command line are written out in the package and call the runtime by name, so a reader follows them without opening ServeMI's code. The runtime holds what is the same for every model, as functions, with no base class to look through (D-003, D-004, D-048).
3. **Generated documents are output, never edited by hand.** The spec, the package config and the lock (unless the user supplies one with `--lock`) are written by ServeMI and checked by their integrity blocks or hashes. People change the inputs and run the command again (D-024, D-034).
4. **Commands read inputs and write new outputs.** Every command reads files and writes files, with no hidden state. Nothing ServeMI writes ever overwrites one of its inputs: each import and each packaging run makes a new directory (D-026, D-045).
5. **One configuration mechanism everywhere.** ServeMI and every generated package use pydantic-settings, one precedence order, one merge rule and one env-var naming scheme. Users learn it once (D-030). That knowledge is expected of everyone who works with ServeMI itself; a model consumer, who only meets the generated packages, needs none of it: a package's config fields are plain files, variables and `argparse` flags (SRS §2.4).
6. **Automatic is lean and strict; interactive is strict but helpful.** Automatic runs take exactly what they are given and fail listing every gap. Behaviour never depends on the environment, such as whether a terminal is attached or what is installed locally (D-022, D-023).
7. **Loud failures, no silent fallbacks.** Unknown config and env vars fail; every fallback to a later artifact source is logged; a package that couldn't be tested is reported as "not tested", never as a pass (D-032, D-036, D-049).
8. **Decide at packaging time, not at run time.** Dependencies are locked, conversions run and mirror URLs are fixed when a package is generated. At run time a package only verifies, and fails fast on a mismatch (D-035, D-044, D-049). The one exception is an MLflow model whose return form the porter doesn't know: its steps module normalises the return at run time and logs the form to pin (D-023).
9. **Offline after `fetch`.** A package downloads nothing at inference time (D-049).
10. **Opinionated over configurable.** Fixed contracts (one canonical IO definition, the model's `__init__(artifact_paths, inference_args)`, the steps module's `load`, `preprocess` and `postprocess`, one environment per spec, separate calls for single items and batches) beat options. This is not a general-purpose packaging tool (D-014, D-016, D-017, D-019, D-028).
11. **A small, fixed first-party set.** No plugin interface; independent tools build on the spec library instead (D-006).
12. **Prototyping over performance.** Clarity and coverage come first (CON-3).
13. **The spec defines the runtime's behaviour.** A package accepts nothing beyond the exact form its spec declares unless the spec says so: what is cast is the spec's `io.casting` (`safe` by default, or `exact`), and the generated IO classes are otherwise strict, so no flexibility of a library's creeps through unstated (CON-10, D-062).
14. **Names say what they are.** Every name a generated package derives from the package name is prefixed `servemi-model-` (D-063); a package is recognisable by its name alone, and the names are explicit rather than short.

## 3. Design Views

### V-001 System context
- **Viewpoint:** Context
- **Implements:** SRS §1.2, §2.1
- **Representation:**

```
 Model porter                                        Repository maintainer
      │ servemi import <source> <ref>                       │ bulk tooling (P2)
      ▼                                                     ▼
 ┌─────────────────────────────── ServeMI (packaging time) ────────────────────────────────┐
 │                                                                                         │
 │  model source ──▶ importer ──▶ spec workspace ──▶ packager ──▶ package run ──▶ archive  │
 │  (code, MLflow,              (user code, steps   (config, lock,  (src, wheel,   (index, │
 │   timm, HF…)                  module, spec,       generate,       deb…, test     apt,   │
 │                               suggested config)   assemble;       result)        mirror)│
 │                                                   then test)                            │
 └──────────────────────────────────────────────────────────────────────────────────┬──────┘
                                                                                    │ install
                                                                                    ▼ + fetch
 Model consumer ◀── CLI (JSON) · Python API · REST · ROS ◀── installed package
```

- **More information:** ServeMI is only present at packaging time. It never sits between the consumer and the model at run time (D-003). Docker images containerise the Python, deb, REST and ROS packages (D-040).

### V-002 Component composition
- **Viewpoint:** Composition
- **Implements:** R-REUSE-001, R-INST-001, R-FUNC-REPO-005
- **Representation:** one monorepo, one uv workspace, every distribution released together (D-007).

| Distribution | Holds |
|--------------|-------|
| `servemi-spec` | The spec schema (pydantic models), validation, YAML and JSON (de)serialisation, the integrity check. Library only, apart from the strict YAML loader, the merge rule and level loader, and the table of configuration scopes, which ServeMI's tools and the inference runtime both use (`servemi_spec.yamlconf`, MVP-D-002, MVP-D-029). |
| `servemi-cli` | The `servemi` CLI (import name `servemi`, D-065); import (download, canonicalise, extract, merge, workspaces, suggested config); the pure-Python importer; `servemi package` and the package-config machinery; config migration (P6). |
| `servemi-import-<src>` | One per other importer (mlflow, timm, onnx, cog, hf), with the steps-module templates it writes. |
| `servemi-package-<packager>` | One per packager (python, deb, rest, ros, conda, onnx), each with its templates and the files only its own packages need (e.g. the REST server's serve-session client; MIT-0, D-008). |
| `servemi-inference-runtime` | What a generated Python package imports at run time (R-FUNC-PKG-002, D-003, MVP-D-050): configuration, wire format, the command-line helpers the package's `cli.py` calls, serve sessions, artifacts, codecs. Depends on `servemi-spec` and the libraries the wire adapters use; installed in the model's environment, so its ranges are open-topped (except the exact pin of `servemi-spec`, as for every ServeMI distribution, MVP-V-001). |
| `servemi-docker` | The containerising tool (D-040). |
| `servemi-archive` | The archive layout as a library, publishing into it, and one opinionated HTTP server (D-050). |
| `servemi-bulk` | The bulk tooling (P2): packaging, testing, licence review and publishing of model libraries, and the dependency-range search (R-FUNC-REPO-001–003, R-FUNC-REPO-007). |

### V-003 Spec information model
- **Viewpoint:** Information
- **Implements:** R-FUNC-SPEC, R-FUNC-CFG-003, R-FUNC-CFG-004
- **Representation:** an illustrative spec, in the docs style of D-056 (nested blocks are schema fields, inline `{…}` / `[…]` are values). Field names are fixed in the MVP design document.

```yaml
servemi_spec: "1"                           # = ServeMI major version
metadata:
  name: resnet50-imagenet                   # package resnet50-imagenet, env prefix RESNET50_IMAGENET
  version: 1.0.0
  description: ImageNet classifier, ResNet-50.
  license: apache-2.0                       # extracted from the source; evidence in the sidecar (D-051)
  authors: [...]
  source: https://...
environment:                                # one hardware environment (D-016)
  name: cu124                               # optional; spec name = resnet50-imagenet-cu124
  python: ">=3.10,<3.14"
  dependencies: ["torch>=2.4,<2.6", "torchvision>=0.19,<0.21"]   # ranges; the lock freezes them
  index: https://download.pytorch.org/whl/cu124                  # accelerator index
  devices: [cpu, cuda]
  system: {apt: [], conda: []}              # P3 / P5
artifacts: {                                # upstream sources only; mirrors go in the package's manifest
  weights: {source: "https://huggingface.co/org/repo/resolve/<commit>/model.safetensors", sha256: "...", size: 102400000},
  labels: {source: bundled, path: labels.json, sha256: "...", size: 21000},
}
model:
  code:
    dir: code                               # the workspace's code/ (D-026)
    entry: "resnet_wrap.model:ResNetModel"  # the user's class (pure Python)
    steps: "_steps"                         # the steps module import wrote (D-028)
  inference_args: {                         # JSON Schema per field (D-012)
    device: {type: string},                 # reserved, filled from runtime config
    half_precision: {type: boolean, default: false, description: "Run in float16."},
  }
$defs: {                                    # named record types (D-012)
  Prediction: {type: object, required: [label, score], properties: {label: {type: string}, score: {type: number, minimum: 0, maximum: 1}}},
}
io:
  batched: true
  inputs: {
    image: {kind: tensor, dtype: uint8, shape: [{name: h, min: 32, max: 4096}, {name: w, min: 32, max: 4096}, 3], description: "RGB image, height × width × channels."},
  }
  parameters: {top_k: {type: integer, minimum: 1, default: 5, description: "How many labels to return."}}
  outputs: {predictions: {kind: python, schema: {type: array, items: {$ref: "#/$defs/Prediction"}}}}
examples: [
  {
    request: {inputs: {image: {file: examples/cat.npy, sha256: "..."}}, parameters: {top_k: 1}},
    response: {outputs: {predictions: [{label: tabby, score: 0.91}]}},
    tolerance: {atol: 1e-2},
  },
]
integrity:                                  # written by import, never by a precedence level (D-024)
  spec: "<sha256>"
  code: {resnet_wrap/model.py: "<sha256>", _steps.py: "<sha256>"}
```

A generated package config, also illustrative. It is written into a package run, `packages/<spec name>/<packager>/<UTC timestamp>/` (D-026). An extending packager's config is a superset of the one it extends (D-033):

```yaml
packager: deb
package: {name: resnet50-imagenet-cu124, version: 1.0.0+servemi1, env_prefix: RESNET50_IMAGENET}
environment: {python: "3.12"}               # a selection from the spec's range (CON-9)
archive: "file:///home/<user>/.local/share/servemi/archive/"    # target archive (D-049)
deb: {release: noble, arch: amd64, install_root: /opt/servemi-model-resnet50-imagenet-cu124}
integrity: {package_config: "<sha256>"}
```

- **More information:** ServeMI's pydantic models are the only definition of the spec schema; one model per IO kind (D-011). Python-kind types, parameters, inference args and named record types are stored as a restricted JSON Schema subset, in the form pydantic's `model_json_schema()` exports, with records in `$defs`. ServeMI's own mapping turns them into exact annotations in the generated `_schema.py`, and the generated models' exported schema must equal the stored one (D-012). Every field may carry a `description`, which reaches the docstrings, JSON Schema and OpenAPI (R-FUNC-SPEC-020). JSON wire forms copy the libraries' own, implemented by ServeMI's codec: a tensor is numpydantic's round-trip form `{"type": "numpy", "dtype", "shape", "value"}` with `value` nested; a table is a list of row objects, Pandera's records (D-015, D-047; *revised in the MVP phase, MVP-D-057: a tensor was `{"dtype", "shape", "data"}` with `data` flat*).

### V-004 Logical abstractions
- **Viewpoint:** Logical
- **Implements:** R-FUNC-IMP, R-FUNC-PKG, R-FUNC-SPEC-010
- **Representation:** the interfaces that ServeMI's own importers, packagers and codecs implement and the CLI calls, as `typing.Protocol` classes, and the steps module an importer writes. They are internal: not a plugin interface, with no stability promise, and nothing outside ServeMI implements them (D-006). The signatures are illustrative; the MVP design document fixes them.

```python
class Importer(Protocol):
    name: str                          # its `servemi import <name>` subcommand
    config: type[BaseSettings]       # its own options, e.g. MLflow's output_form (D-023)
    def import_(self, ref: str, workspace: Path) -> PartialSpec: ...   # write user code and steps module into workspace/code; return the extracted level

class Packager(Protocol):
    name: str
    package_config: type[PackageConfig]   # subclasses the config of the packager it extends (D-033)
    def generate(self, spec: Spec, config: PackageConfig, lock: Path, out: Path) -> None: ...
    def assemble(self, src: Path, out: Path) -> Path: ...          # standard tools: uv build, dpkg-deb, …
    def install(self, dist: Path, lock: Path, env: Path) -> None: ...   # a clean install, for `servemi package test`

class Codec(Protocol):
    media_type: str
    def encode(self, value, schema: IOField) -> bytes: ...
    def decode(self, data: bytes, schema: IOField): ...

# The steps module an importer writes into code/ (D-028). The package wrapper calls
# load once, then preprocess → call → postprocess for every request.
def load(artifact_paths: ArtifactPaths, inference_args: InferenceArgs) -> Callable: ...
def preprocess(inputs: Inputs, parameters: Params): ...    # the spec's IO → what the callable takes
def postprocess(raw) -> Outputs: ...                      # what the callable returns → the spec's outputs
```

`PartialSpec` and `Spec` are separate types, so an incomplete spec can't reach `generate` (R-FUNC-SPEC-002). `servemi package` runs its stages in order: config, lock, `generate`, `assemble` (D-045). `servemi package test` calls `install`, then `fetch` and the package's own `test` (D-036).

### V-005 Workflow, spec workspaces and package runs
- **Viewpoint:** Interaction + Information
- **Implements:** R-FUNC-IMP-014, R-FUNC-CFG-004, R-FUNC-PKG-015, R-FUNC-PKG-016, R-FUNC-PKG-018, R-FUNC-PKG-020
- **Representation:** a working directory after one import and one Python packaging run (D-026):

```
specs/
├── .gitignore                         # ignores everything
└── resnet50-imagenet-cu124/           # spec name
    ├── latest -> 20261124T100211Z
    └── 20261124T100211Z/              # one import run
        ├── code/                      # the user code copy and the steps module
        ├── examples/                  # bundled example files (and other bundled files)
        ├── spec.yaml                  # only on success
        ├── spec-provenance.yaml
        └── suggested-config.yaml      # always
packages/
├── .gitignore                         # ignores everything
└── resnet50-imagenet-cu124/           # spec name
    └── python/                        # packager
        ├── latest -> 20261124T101530Z
        └── 20261124T101530Z/          # one packaging run
            ├── package-config.yaml
            ├── package-config-provenance.yaml
            ├── suggested-package-config.yaml
            ├── pylock.toml
            ├── src/
            ├── dist/
            └── test-result.yaml       # written by `servemi package test`
```

The commands, each reading files and writing new ones:

```
servemi import python ./resnet_wrap [--config my.yaml …] [--<field> value …]   → a new spec run; latest moves to it
servemi import python ./resnet_wrap --config specs/<name>/latest/suggested-config.yaml   (re-import)
servemi spec validate specs/<name>/latest/spec.yaml
servemi package python <spec> [--package-config p.yaml …] [--lock my-pylock.toml]
                                        → a new packages/<name>/python/<run>/: config, lock, src/, dist/
servemi package test packages/<name>/python/latest/dist/<pkg>.whl             → test-result.yaml in that run
servemi import-and-package python python ./resnet_wrap [--config …] [--package-config …]   (importer, packager, model)
servemi-import-python ./resnet_wrap, servemi-package-deb <spec>   the same commands under the names of their distributions
servemi-archive publish packages/<name>/python/latest/dist/<pkg>.whl          → the archive (needs a passing test)
servemi-docker packages/<name>/deb/latest/dist/<pkg>.deb                      → a Dockerfile and context (P3)
```

### V-006 Generated Python package layout
- **Viewpoint:** Composition
- **Implements:** R-FUNC-PKG-005, R-FUNC-PKG-012, R-FUNC-PKG-013, R-BUILD-002, R-INT-020–022, R-INT-026
- **Representation:** illustrative.

```
servemi_model_resnet50_imagenet_cu124/
├── pyproject.toml            # name, version, licence, ranges, the [pinned] and [test] extras
├── README.md                 # install commands, usage, model card
├── src/servemi_model_resnet50_imagenet_cu124/
│   ├── __init__.py           # the package wrapper Model (its steps written out: typed predict, predict_batch), Config; Inputs, Params, Outputs (D-048)
│   ├── _model/               # the workspace's code/: user code and steps module, imports rewritten (D-029)
│   ├── _schema.py            # pydantic IO models, single and batch forms, with docstrings (generated)
│   ├── _config.py          # the config classes (generated)
│   ├── _artifacts.json       # artifact manifest: names, checksums, sources (D-049)
│   ├── _examples/            # the spec's examples, for `test`
│   ├── _servemi/             # embedded spec, package config, lock and both sidecars
│   ├── cli.py                # predict | serve --stdio | fetch | test | --version (argparse, calling the runtime's helpers)
│   └── __main__.py           # python -m runs cli.main
└── tests/test_examples.py    # thin pytest wrapper around `test`
```

### V-007 Serve-session lifecycle
- **Viewpoint:** State dynamics + Concurrency
- **Implements:** R-FUNC-INF-002, R-FUNC-INF-003, R-REL-001, R-REL-004, R-PERF-001
- **Representation:**

```
caller (ROS node / REST server / script)            <pkg> serve --stdio   (model's own env)
   │ spawn ─────────────────────────────────────────▶ LOADING ──(load error)──▶ error frame, exit ≠ 0
   │ ◀──────────────────────────── ready frame ──────── READY
   │ request frame (single | batch) ──────────────────▶ BUSY ──▶ response / error frame ──▶ READY
   │ close stdin ─────────────────────────────────────▶ EXITING (exit 0)
```

- **More information:** frames are length-prefixed and carry the codec's media type, so later binary codecs share one transport. One request at a time; no socket, daemon, idle timeout or sharing (D-046). Three rules keep the session robust: frames go to a private copy of stdout while fd 1 is pointed at stderr; the client always drains stderr; the child sets `PR_SET_PDEATHSIG` so it dies with its parent.

### V-008 Packager layering
- **Viewpoint:** Deployment
- **Implements:** R-FUNC-PKG-004–011, R-FUNC-PKG-014
- **Representation:**

```
# arrows = Python dependencies between packager distributions (D-033)
python ──▶ deb   (thin: postinst makes an env under /opt/<pkg> with uv, installs from the lock, runs fetch; D-038)
     │      ├──▶ rest  (own env; drives the model through serve --stdio)
     │      └──▶ ros   (own env; the node owns a serve --stdio session)
     ├────▶ onnx (a Python package form that runs an ONNX export with onnxruntime; export written to the archive mirror)
     ├ ─ ─▶ tensorrt, … (Vision: more converting packagers, D-044)
     └────▶ conda

servemi-docker: a separate tool that containerises an assembled package (D-040)
```

## 4. Decisions

### Foundations

#### D-001 The spec is the single, complete source of truth
- **Context:** Tools that work things out at run time (MLflow) are opaque and fragile.
- **Options:** (a) work things out from the model at run time; (b) a partial spec plus defaults applied by each packager; (c) a complete spec, with every default resolved when the spec is made.
- **Outcome:** (c). Packagers stay simple and predictable; defaults are a concern of import only.

#### D-002 Four configuration scopes; the package config only selects
- **Context:** One model is packaged many ways. Package-specific facts (env prefix, Ubuntu release) don't belong in the model's identity, and nothing should let model facts drift into package configs, where importers, `test` and the generated interfaces can't see them.
- **Options:** for placement: (a) no rule, rely on review; (b) a stated principle with a placement test; (c) (b) plus enforcement (closed schemas, validated selections, a lint across sibling configs). For overrides: no overrides, a free overlay, a whitelisted overlay.
- **Outcome:** four scopes: the **spec** (what the model is, including its compatible environment), the **package config** (one package: mechanics, the target environment, the target archive), **runtime config** (how an installed package behaves) and **request parameters** (per call). Placement follows (b), CON-9's test: could two package configs for one spec set the field differently and both be right? If not, it belongs in the spec. The package config never overrides the spec; it selects from ranges and sets the spec declares (e.g. the target Python) through a dedicated field type (e.g. `Choice`), validated against the spec.
- **Revisit:** (c) once there are other contributors.

#### D-003 Generate the code that depends on the spec; keep the rest in one runtime library
- **Context:** Deep abstraction layers make serving logic hard to follow. The requirement is R-FUNC-PKG-002; this records why.
- **Options:** (a) a generic runtime that reads the spec; (b) fully generated, standalone code; (c) generated glue on a small, stable runtime library; (d) vendored copies of a runtime library.
- **Outcome:** (b). A generated package depends only on its model's dependencies plus small, common libraries (pydantic, numpy…). Accepted cost: a ServeMI fix reaches a package only when it is regenerated, which bulk tooling automates anyway.
  - **Revised in the MVP phase (MVP-D-050): (c).** Every package carried the same 1,400 statements of configuration, wire format, command line and artifact code, with the 6% that depends on the spec written beside them in a shape (a module passed as a value, a generic wrapper with a cast subclass) that made it hard to follow. A generated package now imports one library, `servemi-inference-runtime`, whose requirements have lower bounds and no upper ones so that it asks little of a model's environment, and the spec-dependent code (the IO classes, the typed `predict` and `predict_batch`, the config) is rendered into the package. Options weighed: keep (b) and only render the wrapper; (c) with one library; (c) with a light core and extras for tensors and tables (rejected: conditional requirements for little gain). Accepted cost: a runtime release reaches an installed package by upgrading the library, so the API the generated code calls stays compatible, and the generated code names the first release that has it.
  - **Revised in the MVP phase (MVP-D-054, MVP-D-055):** the rendered code had become a thin shell: `predict` called a base-class method that called a runtime function before the model ran, and the command line was the runtime's own hand-written parser. The package now writes out its steps (the wrapper's construction, `preprocess` → model → `postprocess`, batching, and an `argparse` command line in `cli.py`), and the runtime is a set of named functions they call. Clarity and a lack of abstraction in the generated code are design principle 2.

#### D-004 Generated code: Jinja templates for what the spec decides, checked by ruff in CI
- **Context:** Generated packages must be readable and deterministic (*at the time: and carry their own runtime; revised in MVP-D-050*).
- **Options:** (a) static files plus Jinja for spec-dependent parts; (b) Jinja for everything; (c) AST/libcst codegen; (d) string building. Formatting: (i) run ruff at generation; (ii) ruff format only; (iii) none; (iv) none at generation, ruff-clean output enforced in CI.
- **Outcome:** (a) + (iv). Runtime modules are ordinary, tested `.py` files; only spec-dependent files are templates (*revised in MVP-D-050: the runtime modules are a library the package imports, no longer copied*). Generation never runs a formatter, so output depends only on ServeMI's code; CI runs a pinned ruff over the generated output of reference models. Copied user code is left as written and excluded from that check.

#### D-005 pydantic, numpydantic and Pandera for the spec and IO schema
- **Options:** pydantic with numpydantic and Pandera; attrs + cattrs; msgspec; JSON Schema as the primary source.
- **Outcome:** pydantic (CON-4) for the spec and the python kind, numpydantic for reading a model's tensor annotations (a generated package doesn't depend on it, MVP-D-049), ServeMI's own `Tensor` check for tensors in generated code (numpydantic neither casts dtypes nor has a zero-dimension shape; *revised in the MVP phase, MVP-D-057*) and Pandera for tables (D-015): their JSON Schema (also the stored form of python-kind types, D-012), familiarity, and tensor shape and table column support. The pydantic models stay the definition of the spec schema itself. Pandera is a requirement of the runtime (MVP-D-050).

#### D-006 No plugin interface; independent packagers work from the spec
- **Context:** A public plugin contract is a stability promise one developer has to keep (CON-5), and separate distributions need to be found from the MVP on.
- **Options:** (a) a documented plugin interface in the MVP; (b) discovery in the MVP, a stable interface later; (c) hard-coded built-ins now, entry points later; (d) one distribution, split later; (e) no plugin interface.
- **Outcome:** (e). Importers, packagers and codecs are a fixed first-party set, resolved by name from a table; the CLI names the distribution to install if one is missing. Others write **independent packagers** on `servemi-spec`. The public interfaces are the spec schema, the wire format and the generated CLI/API. Each importer is its own `servemi import <source>` subcommand; there is no source detection.
- **Revisit:** if several independent packagers repeat glue that a hook would remove.

#### D-007 One monorepo with a thin core
- **Options:** (a) monorepo, fat core; (b) monorepo, thin core; (c) a repo per distribution.
- **Outcome:** (b). One uv workspace holding `servemi-spec`, `servemi-inference-runtime`, `servemi-cli` (the `servemi` command; *revised in the MVP phase*, D-065), one distribution per packager and per external importer, `servemi-docker`, `servemi-archive` and, from P2, `servemi-bulk`, all released together, so a schema change is one PR. Distributions are named after the command they extend: `servemi-import-<source>` and `servemi-package-<packager>`.
  - **Revised in the MVP phase (MVP-D-002, MVP-D-050):** the strict YAML loader and merge rule live in `servemi-spec` (ServeMI needs them without any packager), everything a generated Python package imports lives in `servemi-inference-runtime` (which depends on `servemi-spec` for the loader and so adds no ServeMI tool to a model's environment), and a packager's own files (the REST session client) in that packager. Options weighed: everything in `servemi-package-python` with `servemi` depending on it; two copies kept in sync; the loader in the runtime with `servemi-spec` depending on it (rejected: it would put numpy and pandas in ServeMI's own install); this split. V-002 records it.

#### D-008 MIT, with MIT-0 for everything written into packages
- **Context:** A generated package should carry only the licence in its spec, but the templates (and the REST app and the MLflow steps module) are ServeMI's own text written into it (D-004).
- **Options:** (a) the copied files (runtime modules, templates) MIT-0 at source, the rest MIT; (b) all of ServeMI MIT-0; (c) everything MIT, and packages carry ServeMI's notice; (d) MIT plus a custom output exception.
- **Outcome:** (a). Everything ServeMI writes into a package is MIT-0, which needs no notice. The runtime library, which a package imports and doesn't contain, is MIT (*revised in MVP-D-050; its modules were MIT-0 files copied into every package*). The files written into packages carry SPDX `MIT-0` headers, a CI check enforces them, and CONTRIBUTING.md says contributions to them are MIT-0 (R-COMP-001).

### Vocabulary

#### D-009 Packagers and packages; the lifecycle stages
- **Context:** "Target", "package type" and "packager" named one thing, "package" meant several, and "build" named several stages.
- **Options:** (a) keep "target" with a tighter glossary; (b) separate "package type" and "packager"; (c) **packager** for the component, **package** for its output, named by kind. For the artifact command: `prep`, `download-artifacts`, `fetch`, `pull`, an `artifacts` command group.
- **Outcome:** (c), and `fetch` (as in `cargo fetch`: get everything now so later commands run offline). Stages: import (download, canonicalise, specify) → packaging (config, lock, generate, assemble) → install (install, `fetch`) → inference. Bare "build" is reserved for third-party tools (`uv build`, `docker build`).

#### D-010 Import vocabulary: import, canonicalise, specify, extract
- **Context:** The stage from model to spec does two things, producing model code and producing the spec, and needs words that don't clash with ML terms.
- **Options:** umbrella: *wrap*, *specify*, *import*. Model track: *canonicalise*, *conform*, *adapt* (clashes with LoRA adapters), *normalise* (a preprocessing term). Spec track: *specify*, or alternatives such as *describe*, *declare*, *define*, *formalise*, *codify*. Reading values without running the model: *extract*, *inspect* (clashes with the verification method), *introspect*, *parse*, *derive* (clashes with derived artifacts).
- **Outcome:** **import** is the umbrella; **canonicalise** is the model track (bringing a model into one standard form: its code plus the steps module that adapts it to the spec's IO, D-028, pairing with the canonical wire format); **specify** is the spec track (a spec *is* a specification); **extract** is reading values without running the model. *Inference* always means running a model on inputs, so "infer" is not used for extraction. The artifact is always *the spec*.

### Spec

#### D-011 Three IO kinds, each with its own pydantic schema model
- **Context:** Tensors, tables and Python values have different shape, batching and validation rules.
- **Options:** (a) one generic field model; (b) MLflow-style ColSpec/TensorSpec plus loose types; (c) `TensorSpec | TableSpec | PythonSpec` as a pydantic discriminated union on `kind`. For parameters and inference args: (i) python kind only; (ii) any kind with a non-batched form; (iii) python and unbatched tensors.
- **Outcome:** (c) and (i). Each kind defines its batch item (first dimension, row, element); only tensors have resizable dimensions; kinds do not nest. Parameters and inference args are always python kind, and batch rules apply to inputs and outputs only; small vectors are python `list[float]`. Widening later is additive.

#### D-012 Python-kind types are a restricted JSON Schema subset, as pydantic exports it
- **Context:** Python-kind IO fields, parameters, inference args and named record types need a type notation in the spec that any tool can read, that maps exactly onto pydantic, and that never puts Python code in YAML strings.
- **Options:** (a) annotation strings (`"list[str]"`), parsed with `ast` against a whitelist; (b) full JSON Schema; (c) our own structured grammar; (d) annotation strings as the source, JSON Schema exported; (e) a restricted JSON Schema subset, in the form pydantic's `model_json_schema()` exports, with our own generator and a round-trip check. Also considered: JSON Schema with `x-python-type` hints (annotation strings in a wrapper, and a custom dialect).
- **Outcome:** (e). The allowed keywords are `type`, `items`, `prefixItems`, `anyOf`, `enum`/`const`, `minimum`/`maximum`, `minLength`/`maxLength`, `pattern`, `format` (`date-time`, `date`, `time`), `contentEncoding: base64`, `$defs`/`$ref`, `default` and `description`. Anything else is rejected, naming the field. The MVP design document fixes the exact list, and adds the keywords pydantic's export of these forms needs: object properties and maps, list and tuple lengths, strict bounds (revised in the MVP phase, MVP-D-004). Named record types are the spec's `$defs`, referenced with `$ref`. ServeMI's own small mapping (not datamodel-code-generator) turns the subset into exact annotations in the generated `_schema.py`. It is lossless because the subset already fixes the ambiguous cases: bytes are always base64, datetimes always timezone-aware, and there are no arbitrary classes. **Invariant:** the generated model's `model_json_schema()` equals the stored schema, tested for every spec. `bytes`, `datetime`, `date` and `time` are supported, which MLflow's JSON handling gets wrong. Matching pydantic's own, language-neutral export matters more than the convenience of short strings. pydantic has no JSON Schema → model direction, so ServeMI owns that mapping, kept honest by the round-trip test. Accepted costs: a wordier spec; config overrides of a type are JSON Schema fragments (rare); generated annotations equal the model's own in meaning, not in text.

#### D-013 Resizable dimensions instead of ragged batches
- **Options:** (a) ragged batches with side-car shapes or offsets; (b) resizable dimensions, the same within a batch, with min/max bounds.
- **Outcome:** (b). The model always gets a dense array; variable sizes across items are the client's concern. The bounds also give TensorRT-style packagers their optimisation profiles.

#### D-014 Single items and batches are separate calls
- **Context:** For tensors the batch dimension makes a single item and a batch distinguishable, but not for python kinds such as `list[str]`.
- **Options:** (a) two calls; (b) the wire is always a batch; (c) an envelope flag; (d) infer from the shape, with a flag where that is ambiguous.
- **Outcome:** (a): `predict` / `predict_batch` in Python, `/predict` / `/predict_batch` in REST, tagged serve-session frames, `--batch` in the CLI. The batch schema adds the batch dimension or list, and JSON Schema and OpenAPI export both. It is uniform across kinds and never guesses.

#### D-015 Tables are typed with Pandera and sent as lists of rows
- **Context:** Most MLflow pyfunc signatures are ColSpec (DataFrame inputs), so the MVP needs the table kind, and pandas has no column type syntax of its own.
- **Options:** for typing: (a) Pandera's `DataFrame[Schema]`; (b) our own `Annotated[pd.DataFrame, Row]` convention; (c) no extraction, columns from config; (d) only sources' own schemas. For the MVP: limit MLflow import to TensorSpec; map ColSpec to a python-kind list of records; the full table kind. For JSON: (i) a list of row objects; (ii) a column dict; (iii) MLflow's `dataframe_split`; (iv) rows, with columns also accepted on input.
- **Outcome:** the full table kind in the MVP, typed with (a), the counterpart to numpydantic, and sent as (i): `[{"age": 31, "city": "Oslo"}, …]`, one object for a single item. Import reads column names, scalar types and whitelisted bounds, and fails on anything the kind can't express. Pandera is a requirement of the runtime (MVP-D-050). MLflow signatures fill columns too (d). One pinned JSON form; column layouts and size optimisations are for later binary codecs (Arrow, Parquet).
- **To verify in the MVP phase:** Pandera's current class syntax, pydantic integration and dependency weight. **Revisit:** if it proves too heavy; (b) is the fallback.
  - **Revised in the MVP phase (MVP-D-015):** the MVP depends on Pandera with no fallback kept ready; if it fails the check, the table kind is decided again rather than switching to (b).

#### D-016 One spec, one hardware environment; one package per spec
- **Context:** Device choice is a run-time concern, but dependencies differ between CPU and CUDA builds, and wheel metadata can't name a package index, so the accelerator build is decided by the index the installer is pointed at.
- **Options:** for the spec: (a) a base environment plus named variants, selected by the package config; (b) one environment per spec. For packages: variants as extras; several builds merged into one wheel; one package per build. For torch selection: (i) accept the default index's build; (ii) the installer passes the accelerator index; (iii) direct-URL dependencies; (iv) treat the default build as "the" CUDA build.
- **Outcome:** (b), one package per spec, and (ii) with (i) as the fallback. `environment` holds the Python range, dependencies, device classes, system dependencies, an optional accelerator `index` (the importer fills it from a small built-in table, e.g. torch + cpu → the PyTorch CPU index, as a `# default`) and an optional `name`. A CPU and a CUDA build are two specs from two imports, which can share a config file plus a small per-environment one. The deb installs from the lock, whose pinned URLs already point at the index's files, so its postinst passes no index (*revised in the MVP phase*: the MVP's deb, MVP-V-014); the README gives hand installers the command; without it the default build installs and `fetch` warns on a mismatch (R-FUNC-INF-013). (iii) fails because uv refuses URL dependencies coming from an index; a dry-run resolution of `torch==2.5.*` gives PyPI's CUDA build without steering and `+cpu` with the CPU index as an extra index, in uv and pip alike.
  - **Identity:** the spec name, which names the workspace and the package, is `<metadata.name>-<environment.name>`, or `<metadata.name>` when the environment has no name. The env prefix comes from `metadata.name` alone, so env config carries over between a model's environments, and the package wrapper is `Model` in every package, so code does too (*revised in the MVP phase, D-048: the wrapper's class name came from `metadata.name`*). Bulk grouping (images, model cards) is by `metadata.name`.
- **Revisit:** if wheel variants (standards work) become usable; if near-identical CPU and CUDA imports become a burden.

#### D-017 The model contract: a fixed `__init__(artifact_paths, inference_args)`
- **Context:** ServeMI isn't a general-purpose packaging tool, so it can be opinionated about how model code is constructed.
- **Options:** entrypoint: (a) a fixed `__init__`; (b) a fixed `setup()`; (c) a configurable method; (d) a classmethod factory. Artifact paths: (i) resolved absolute paths; (ii) relative paths plus a root; (iii) one real model root. Devices: (a) a separate `device` argument; (b) a reserved field in `inference_args`; (c) ambient context; (d) a device-agnostic model moved by generated code.
- **Outcome:** a fixed `__init__`, (i) and devices (b). A pure-Python user class is constructed as `__init__(self, artifact_paths, inference_args)` and called through a typed `predict`; the steps module of every other source takes the same two arguments in `load(artifact_paths, inference_args)` (D-028). `artifact_paths` is a typed class with one `Path` per artifact or group (a `dict` would allow no extraction and turn typos into `KeyError`s). `inference_args` is a pydantic class recorded in the spec and set through runtime config. If it declares `device`, ServeMI fills it from runtime config as a string; setting it directly is rejected, and a spec with devices beyond `cpu` requires it. Reserved fields leave room for more later. From P3: a wider range of signatures (D-019) and a name-based device-field warning.

#### D-018 Parameters are one `parameters` argument, a pydantic `Params` class
- **Options:** (a) flat keyword-only arguments after `*`; (b) a separate `parameters` dict; (c) a generated, typed parameters object; (d) one request object; (e) flat keywords for callers, a dict or object for the model.
- **Outcome:** (c). Parameters travel as one argument, separate from inputs, mirroring the wire format's `{inputs, parameters}` and MLflow's `params`. Callers pass a generated `Params` instance to the package wrapper (`model.predict(Inputs(image=img), Params(top_k=1))`), or leave it out when every parameter has a default (D-048). The model receives it validated, with defaults filled in. A pure-Python model declares its own pydantic class for it, within the python-kind subset (D-012); a plain `dict` annotation is rejected, since nothing can be extracted from it. From P3, `TypedDict` and dataclasses are accepted as declarations too.
- **Revisit:** together with D-048's keyword convenience, if callers ask for it.

#### D-019 One canonical IO definition; import maps the model's code onto it
- **Context:** A model's inputs and outputs need one definition that packagers, the wire format and callers share, while model code comes in many shapes. Only the definition has to be single: the shape of the user's code is import's concern.
- **Options:** for the definition: (a) the user's class is canonical, in any of several shapes, with a spec field recording the shape; (b) a canonical model class that import always writes, in one shape, plus a package wrapper; (c) that canonical class as the public API; (d) one class generated at packaging, from a model-kind union in the spec with per-kind templates in the packagers; (e) the spec's IO schema as the one definition, with importers writing a steps module that adapts model code to it. For the user's class in the MVP: one fully typed shape; a few common shapes, fully typed; any shape, with gaps filled from examples and config.
- **Outcome:** (e). The spec's IO schema is the one definition. Generated packages expose it as pydantic `Inputs`, `Params` and `Outputs` classes and their batch forms, and the wire format uses the same names. Import accepts model code only once it maps onto that definition unambiguously, asking (interactive) or reading config, and otherwise failing with the gaps listed. In the MVP, a pure-Python class declares its inputs as typed named arguments or as one pydantic class, and returns a pydantic class, one annotated value for a single output, or a plain `dict` whose output names and types come from the examples or the config. The steps module (D-028) adapts between that shape and the definition; nothing else runs between the wire and the model. (a) made "canonical" mean two things and every packager handle every shape. (b) and (c) wrote a class at import that can't know the package config's config and duplicated the package wrapper (D-048). (d) would put every importer's knowledge into the packagers and leave independent packagers unable to handle most sources (D-006).
  - **Revised in the MVP phase (MVP-D-010):** extraction reads annotations statically, so an annotation can be fine Python and still unreadable (an alias resolved only at run time, a computed bound). Options weighed: fail the import; a per-field skip list; treat it as a gap; an importer setting that turns off reading annotations. Outcome: an annotation that is missing or can't be read statically is a gap, filled from config like any missing field, and the pure-Python importer's `extract_io` setting turns off reading annotations altogether, leaving only the call shape. One that resolves to something the spec can't express still fails. This brings forward the gap part of P3's wider signatures (R-FUNC-IMP-018) for the one case where the porter can simply state the field.
- **Revisit:** if the trivial steps modules of pure-Python models turn out to be noise; then the user's class could be called directly when its shape matches.

#### D-020 Example data is the spec's own examples
- **Options:** (a) a `servemi.describe()` helper; (b) a separate `--example` flag; (c) generate classes from data; (d) reuse the spec's required examples, with typed files per input. For large examples: fit under the bundled cap; fetched like weights; used at packaging only.
- **Outcome:** (d). Facts read from examples (names, kinds, dtypes, rank) are extracted; generalisations (bounds, `Optional`, `int` vs `float`) are suggestions only; two extractors must agree. Example files are bundled, each with its own sha256, and must fit under the bundled cap (about 10 MB is enough); a larger one fails import with a hint (crop, downscale, random data of the minimum shape). Interactive import asks for the examples first.

#### D-021 The spec schema is checked by using it on real models
- **Options:** (a) a reference model corpus in CI; (b) a committed JSON Schema export with an additive-change check; (c) dogfooding through REST and ROS; (d) a published, versioned JSON Schema; (e) none yet: package real models early.
- **Outcome:** (e) while the schema is still moving.
- **Revisit:** before the first release that promises schema stability; (b) is cheap then.

#### D-061 IO groups are kept outside the spec
- **Context:** A model is often replaced by another with the same interface, and the caller hopes it just works. An example request depends only on the IO schema, yet a spec's examples belong to one model and one import. Raised in the MVP phase, where a suggested example (MVP-D-044) was lost between import runs.
- **Options:** (a) a group name in the spec; (b) groups kept outside the specs, a spec's membership computed by matching its IO; (c) groups kept outside the specs, listing their members; (d) no groups: each spec carries its own examples.
- **Outcome:** groups, kept outside the spec, planned for P2, whose bulk imports make the first families of models with one IO (such as ImageNet classifiers) (R-FUNC-SPEC-022, R-FUNC-IMP-029). A group is a relation between specs, not a fact about one model, as a separate table is in a database: (a) would make grouping need a re-import and change the integrity block, and would allow only one group per model. (d) keeps the MVP's behaviour, where a re-import of the same IO starts without the examples the last one suggested. Between (b) and (c), and whether members may extend a group, is open (OPEN-006), leaning to (b) with exact matches. A group holds example requests only, since responses differ between models, and leaves inference args out, since they are per-model setup.
- **Revisit:** when P2 starts.

### Import

#### D-022 Import: one command from model to complete spec
- **Context:** A porter points one command at a model and wants a complete spec back, and for most sources import must also write model code.
- **Options:** separate import and completion steps, or one command; interactive mode as a file to edit or as real prompts; interactive by default, when a terminal is attached, or only on request; for `-i` without a terminal: error, fall back to automatic with a warning, silently automatic; re-importing over generated code: rewrite it, write it once, rewrite it if unchanged.
- **Outcome:** `servemi import <source> <ref>` downloads (into a cache, for extraction and checksums), canonicalises and specifies in one run. **Automatic** is the default; **interactive** means real prompts, only with `-i`, and `-i` without a terminal is an error, since behaviour must not depend on the environment. **Defaults** (safe, or a name that can't make a package wrong, such as MLflow's bare output named `predictions`) are applied automatically and logged; **suggestions** (anything that could make a package wrong) need a person, so automatic import fails listing every gap. Some fields have no default (licence, authors, a real example); a licence the source declares is extracted (D-051). Interactive mode shows current values and records the full resulting value. Env vars may set spec fields, and import prints every value it took from them. The steps module is rewritten by every import; a porter who wants to change it writes their own pure-Python class instead, which import then only maps. Only the merged spec is validated.

#### D-023 Extraction is deterministic; no probing; source ambiguity is resolved in the steps module
- **Context:** Some IO details can be read from a model's files; others would need running it; some source formats leave a choice open (an MLflow ColSpec output may come back as a DataFrame, a list of dicts or a Series).
- **Options:** probing (running the model at import): for MLflow only, a general `servemi probe`, interactive only, or none. For ambiguous source types: a fixed default form per type; a suggestion; normalising in generated code; a new "convention" category. For MLflow's return form: (i) always normalise at run time; (ii) the porter must state it; (iii) the porter states it or chooses `unknown`, which normalises at run time and reports the form to pin. Where the answer is kept: an importer setting recorded in the suggested config; a spec field; a flag only; a suggestion printed at run time.
- **Outcome:** extraction reads only the model's files at a resolved revision plus the libraries `meta` records, never the machine; a value that depends on the local environment is a suggestion. No probing: `test` shows mismatches and prints the observed output schema as a suggested snippet. Ambiguity is resolved in the steps module the importer writes. For MLflow, named ColSpec columns are extracted (table kind) and an unnamed single column becomes a python-kind list. The MLflow importer takes an **output form** setting, (iii): what `mlflow.pyfunc`'s `predict` returns for this model (e.g. DataFrame, Series, ndarray, list of records, single value; the MVP design document fixes the list) or `unknown`, the logged default. With a known form, `postprocess` converts exactly that form, and any other return is an error naming both forms. With `unknown`, it normalises whatever comes back and logs a warning once per process naming the observed form and the setting to pin it with; `test` and `servemi package test` show it. Nothing at run time writes a file. The setting is an input to the importer only: it shapes the steps module, is never a spec field, and the provenance sidecar's `meta` lists it. This is ServeMI's only adaptation at run time, so it stays explicit and tells the porter how to remove it. Drift between code and spec is left to `test`.
  How importer config in general are given, and whether the suggested config records them for re-import, is fixed in the MVP design document.
- **Revisit:** if another importer meets an ambiguity that only running the model can settle.

#### D-024 The spec is generated output, with an integrity block
- **Context:** The spec repeats the IO surface of the model code on purpose: packagers read the spec instead of importing user code, so packaging needs none of the model's dependencies. Hand edits would make the copies disagree.
- **Options:** (A) the spec is generated output with hand edits detected; (B) a hand-editable spec, re-extracted at packaging (needs the user's module importable then); (C) no repetition, packagers import the code (breaks D-001); (D) one owner per field. For detecting edits: a checksum in the provenance sidecar; the same, accepting specs without a sidecar as hand-written; a checksum in a header comment; rejection unless `--hand-written`; a checksum field in the spec.
- **Outcome:** (A), with a checksum field. `spec.yaml` has a "generated; edit the suggested config instead" header and a top-level `integrity` field: the checksum of its data (canonical serialisation, without that field) and of every code file in its workspace. No precedence level can set it. `spec validate` and every packaging command reject a missing or mismatched one. Hand-written specs and specs from other tools are not accepted (OPEN-004). The provenance sidecar is purely informational in the MVP; from P3, `spec validate` also compares the spec with the merge of the levels its sidecar records and reports a stale spec, which packaging rejects (R-FUNC-IMP-013). Spec files are YAML only; `servemi-spec` offers JSON (de)serialisation and the integrity check as library functions.
- **Revisit:** (C), if the IO copy causes trouble; OPEN-004.

#### D-025 The suggested config is where users change a spec
- **Context:** Users need one file that shows what shaped the spec and that they can feed back in, without it repeating or freezing other inputs.
- **Options:** what it holds: (a) live values only for the run's own inputs; (b) every applied value, the non-own ones commented with an origin marker; (c) a full snapshot with defaults as seeds; (d) a snapshot stripped of matching values. Suggestions: in every file; only on failure; plus warnings for risky ones; risky ones fail import. Name: `answers.yaml`, `spec.lock.yaml`, `import.yaml`, `spec.resolved.yaml`, split by outcome, one `suggested-config.yaml` always.
- **Outcome:** (b), in every file, named `suggested-config.yaml` and written by every import into its workspace. Live values are the run's prompt answers and flags, plus the live values of a suggested config given as input (it is import's own earlier output, so they carry over). Other `--config` files are referenced as `# config: <path>`, not copied, so a file shared between a model's CPU and CUDA specs stays shared. Every other applied value is a commented line with its origin (`# default`, `# user default`, `# env`, `# extracted`); suggestions are `# suggested` lines, and import ends by saying how many there are. A failed import adds the missing fields, empty. Uncommenting pins a value at the `--config` level; for extracted IO that is an override (D-027). Commented lines aren't input, so no fact is stated twice across import's inputs; the file shows everything that shaped the spec, but alone doesn't reproduce it on another machine. From P3, suggestions that predict a run-time failure (undeclared imports) are also warnings. Making risky suggestions fail import was rejected: transitive dependencies (scipy via scikit-learn) would trip it. File names use dashes and no inner dots.

#### D-026 Spec workspaces
- **Context:** If import writes next to its own previous output and reads it back, it either overwrites an input or needs a merge step.
- **Options:** for the round trip: (a) regenerate and flatten everything; (b) an own file updated in place with a round-trip writer; (c) never write to an input; (d) split inputs from a report. For the workspace: a timestamp or a counter; `latest` as a symlink or a copy; whether failed runs get a workspace; retention; whether commands default to `latest`. For packaging output: inside the spec workspace; per spec name and packager, timestamped; under the spec run, timestamped again; one directory per package, overwritten; a required `--out`.
- **Outcome:** (c), made cheap by workspaces. Every import writes everything (user code and steps module, examples and bundled files, `spec.yaml`, sidecar, suggested config) into a new `specs/<spec name>/<UTC timestamp>/`, and the `latest` symlink moves to it (V-005). Once a porter's config has settled, they copy the suggested config out as their own file and annotate it freely.
  - **Failed runs** get a workspace too, so the incomplete suggested config is always at `latest/suggested-config.yaml`; they have no `spec.yaml` and copy no code. If the spec name isn't known, nothing is written and the error lists the missing fields.
  - **Retention:** every successful workspace is kept; at most `import.keep_failed_workspaces` (default 5) failed ones per spec name; the one `latest` points to is never deleted.
  - **Code is copied in.** The user code directory's Python files go into `code/` beside the steps module, and `model.code.dir` points there, so a workspace is self-contained and its extracted IO describes exactly the code beside it. Accepted costs: editing one's own code needs a re-import, and tracebacks point at the copy.
  - **Package runs** get the same treatment in a tree of their own: every `servemi package` run writes a new `packages/<spec name>/<packager>/<UTC timestamp>/`, with a `latest` symlink per packager, a `.gitignore` and the same retention rule (V-005). A run never overwrites its previous output, which can be an input (a suggested package config passed back with `--package-config`). The package config's provenance sidecar records the spec's name and hash. Rejected: inside the spec workspace (packaging would write into an import's output), under the spec run (a second timestamp level, or overwriting), one directory overwritten per run (breaks principle 4), a required `--out` (no `latest`, no lock reuse by convention).
  - **No default spec:** commands take paths; `latest` only makes them stable. Import writes a `.gitignore` in `specs/` so runs don't clutter a repository.
- **Revisit:** if keeping every successful run grows too large.

#### D-027 Overrides of extracted IO win; the steps module adapts
- **Context:** Any precedence level may override IO extracted from the user's code, yet the user's `predict` stays as written.
- **Options:** (a) code wins: an override is an error; (b) the spec wins at the boundary only; (c) split fields by ownership; (d) only narrowing overrides; (e) an adapter that casts and renames; (f) a pass-through layer that changes only the shape.
- **Outcome:** (f). An override means the extracted value was wrong, so the spec's value stands. The steps module, regenerated on every import, passes the spec's inputs to the user's `predict` in the shape it declares, with no casts, renames or conversions ((e) would hide real mismatches). Validation happens at the boundary as usual, so a real disagreement shows up in `test` and `servemi package test`. The MVP gives no warnings. From P3: a hard warning at import listing each override with file and line (suppressible by an authored value); a once-per-load warning in the package that the import suppression doesn't silence; the overridden interface in `/metadata` and `--version`; the differences listed by `test` and `servemi package test`.
- **Revisit:** if overrides hide real mistakes in practice.

#### D-028 Importers write a steps module: `load`, `preprocess`, `postprocess`
- **Context:** Import never runs the code it writes (no probing, D-023), so that code first runs inside the generated package. It is the importer's glue between the spec's IO and the model's own calls, not a model.
- **Options:** (a) processing steps as data in the spec; (b) a shared helper library; (c) an importer-owned steps module of plain Python; (d) plain Python in an import-written canonical model class; (e) no code at import, per-source templates in the packagers.
- **Outcome:** (c). An importer writes a steps module into the workspace's `code/` with three fixed functions (the three-function contract is fixed; the MVP design document may still rename them):
  - `load(artifact_paths, inference_args)` loads the model and returns what to call: MLflow, the loaded model's `predict`; timm, the module; HF, the pipeline; ONNX, a bound `session.run`; pure Python, the user's class constructed, and its `predict`.
  - `preprocess(inputs, parameters)` takes the spec's validated inputs and parameters to what that callable takes: tensors to a DataFrame, timm's transforms built from its pretrained config, the user's argument shape.
  - `postprocess(raw)` takes the callable's return to the spec's `Outputs`, e.g. MLflow's output-form conversion (D-023).

  The package's pipeline is decode → validate → preprocess → call → postprocess → encode (V-006). The module is always written, so packagers always see the same contract: for a pure-Python model the steps only adapt the shape, and are trivial when the user's class already matches the spec's. The module is covered by the integrity block, and independent packagers get it as plain code (D-006). (a) would turn the spec into a programming language (A1); (d) presented import's glue as a model; (e) would put every importer's knowledge into the packagers.
- **Revisit:** if importers repeat the same processing code; then shared templates.

#### D-029 Model code: Python files only; bundled code is the loader's
- **Context:** Two kinds of code exist: the user code directory (written by the porter) and model-bundled code (MLflow's `code/`, a cloudpickled `python_model.pkl`, HF remote code).
- **Options:** how user code reaches the package: copied in; a pip dependency on the upstream package; a vendored upstream repo; a dependency plus a copied adapter. Which files: the declared directory, or discovery by following imports; everything with excludes, Python files only, `.gitignore`-aware, spec excludes. Model-bundled code: copy it in; a `code` role in artifact groups; leave it to the framework's loader; reject such models.
- **Outcome:** copied in, from one declared directory, Python files only (`*.py`, `py.typed`); other files are skipped with a warning to declare them `bundled`. Import copies them into the workspace's `code/`, the generator copies that, with the steps module, into `_model/` and rewrites imports, and the integrity block holds their checksums. Third-party libraries stay normal dependencies. From P3 an AST-only import scan checks that every import resolves. Model-bundled code stays where its format puts it, and the framework's loader handles it (`mlflow.pyfunc.load_model`).
- **Revisit:** if a format's loader doesn't handle its own code; then the `code` role.

### Configuration

#### D-030 Configuration: pydantic-settings, one precedence order, one merge rule
- **Context:** ServeMI and every generated package need config, and import and packaging build whole documents from several sources. Users who already read pydantic-settings' docs shouldn't have to learn a second system.
- **Options:** setting fields from the CLI: an Ansible-style `-e`; `--answers` plus `--set`; a file only; flags derived from the schema plus `--config`. User defaults below or above extracted values, or extracted IO as binding constraints. `--config` above or below env. Merging: entries with a `kind` replaced whole; a kind change replaces and `null` removes (as Helm and JSON Merge Patch do); data-keyed maps replaced whole; explicit operators (Kustomize `$patch`, Dynaconf `@del`, Hydra `~`); schema-aware merging; path assignment everywhere; leaves by default plus an explicit replace. Env separator: `__` after the prefix; `_` with collision checks at publishing; forbidding names that prefix each other.
- **Outcome:**
  - **Every configurable surface is a pydantic-settings model**, with CLI options derived from it (`CliApp`) rather than hand-written. The Python API takes the same config, so `Model.from_env(device="cuda")` and `--device cuda` share a code path.
  - **One order everywhere**, lowest → highest: defaults → config files read automatically → (extracted values, for the spec) → env → `--config` files (repeatable, later wins) → flags. Explicit beats ambient. User defaults sit below extracted values. The spec and package config fields are built by import-time `BaseSettings` subclasses of the plain models, so packagers reading a spec never pick up env. Any level may override any field (D-027).
  - **Merge rule:** a mapping anywhere means its leaf assignments, and lists are leaves, assigned whole; that is pydantic-settings' `deep_update` (with one exception settled in the MVP, below), so its docs stay correct, and it is what people who write nested YAML expect. A YAML tag **`!replace`** makes a mapping replace the subtree at its path (e.g. a kind change), which is rare, so the rare case is explicit. Flags (`[i]`) and env (`__i__`) may index an existing list element, with no append or negative index. Duplicate keys and overlapping paths within one level are errors. `null` is a plain value. Files are plain nested YAML, with no dotted keys. Entry removal waits for P3: IO from the porter's own code is fixed by that code, so only import-written steps modules need it, and a porter can write their own class meanwhile. From P3, a mixed-kind validation failure suggests the `!replace` line in the suggested config. The same rule applies to the spec, the package config and generated packages' runtime config. ServeMI's own level loader reads and merges every level (files, env, field-path flags) and is the only source of those `BaseSettings` classes, since pydantic-settings' own env and CLI sources can't index lists, detect overlapping paths or record origins (revised in the MVP phase, MVP-D-025; first only the YAML source, for `!replace` and duplicate-key errors, was ServeMI's).
  - **Terms:** the merge sources are **precedence levels**; the four kinds of configuration are **configuration scopes** (D-002). "Layer" is avoided because ML uses it constantly.
  - **Env vars** are `<PREFIX>__<SETTING>`, nested with `__`: `SERVEMI__<KEY>`, `SERVEMI__SPEC__<PATH>`, `SERVEMI__PACKAGE__<PATH>`, and per package `<PREFIX>__…`. A package prefix comes from `metadata.name` with runs of non-alphanumerics collapsed to one `_`, so it never contains `__` and packages whose names prefix each other can't collide.
  - **Flags** for spec and package-config fields are hidden from `--help` (a docs page, linked from P3), and kebab-case, including field paths (`--inference-args.batch-size`); YAML and env keep snake_case.
  - **Provenance:** pydantic-settings doesn't record which source set a field, so ServeMI tracks each value's origin itself, enough for the suggested config's origin markers in the MVP; the per-level record in the sidecar and level names in errors are P3, and `meta` is in the MVP.
  - **Revised in the MVP phase (MVP-D-025, MVP-D-029):** ServeMI's level loader reads every level and is the one source of every config class. The merge follows `deep_update` but for one case: setting a key below a lower level's value that isn't a mapping (a scalar or a list), or an empty mapping over one, fails instead of replacing it, so a mistyped path can't silently wipe a lower level's value. A mapping given on a variable or a flag means its leaf assignments, as in a file. ServeMI's config flags are field flags parsed by ServeMI's own parser like the documents', and listed in `--help` by ServeMI's own help text rather than by `CliApp` (MVP-D-029). A generated package's command line is not derived by `CliApp` either: it is `argparse`, with every config flag written out in the package's `cli.py`, so a model consumer needs no pydantic-settings knowledge, and its flags set a whole list rather than index one element (MVP-D-055; R-FUNC-CFG-002).
- **P3 CLI review:** the whole CLI of ServeMI and of generated packages, including a flag/env spelling for `!replace` (e.g. Hydra-style `:=`) and entry removal.

#### D-031 Config file locations
- **Context:** The deb's postinst runs `fetch` as root, so a package needs a system-wide default for its artifacts directory, and users need a place for their usual spec values.
- **Options:** ServeMI: XDG with two files; `~/.local/servemi/`; `~/.servemi/`; one file with a `spec:` key. Packages: `/etc` only; `/etc` then a user file; install detection; one user file shared by all packages. How a deb sets the artifacts directory: a launcher setting env; an `/etc` file read automatically; editing the installed package. A commented-out user file: written on first run; a `config init` command; a shipped template.
- **Outcome:** ServeMI reads `~/.config/servemi/config.yaml` and `~/.config/servemi/defaults.yaml` (user defaults for specs), keeps caches in `~/.cache/servemi/` and the local archive in `$XDG_DATA_HOME/servemi/archive/`; no `/etc`. Generated packages read `/etc/<pkg>/config.yaml`, then `~/.config/<pkg>/config.yaml`, with no install detection. The deb's postinst writes the `/etc` file, only if it is absent and not as a dpkg conffile, with the artifacts directory under its install root, so removal clears everything and REST and ROS inherit it. From P3, ServeMI and packages write a commented-out user file on first run.

#### D-032 Config migration and re-import; unknown env vars fail
- **Context:** What changes across major versions is field paths in config files; migrating `spec.yaml` itself would break its integrity block.
- **Options:** migrate inputs only, then re-import; migrate inputs and specs; load the previous major in memory; migrate specs only; migrate config files, then re-import. For unknown env vars: fail at import only; warn at run time; fail everywhere.
- **Outcome:** migrate config files, then re-import. `servemi migrate <workspace or config file>…` (P6, since migration isn't a priority) writes `migrated-config.yaml`, never into the old workspace; given a workspace, it migrates its suggested config and lists the referenced `# config:` files still to migrate. Re-importing makes a new workspace with a fresh integrity block. It assumes the original model source is still reachable. Before P6, a major release that changes field paths has no migration tool: users fix their config files by hand, helped by errors that name the renamed field. **Unknown env vars** under ServeMI's or a package's prefix fail everywhere, like unknown flags, naming the field a variable was renamed to in the last major: a warning would let a deployed service run silently on defaults. An advanced setting, `env.reject_unknown`, hidden from `--help`, turns the error into a warning.
- **Revisit:** if model sources disappear often (then re-import from a workspace's own `code/`); if a major release that changes field paths comes before P6.

### Packaging

#### D-033 Packagers compose through Python packaging
- **Options:** (a) a generic `requires` mechanism over output directories; (b) a shared generator library; (c) template inheritance; (d) fully standalone packagers; (e) ordinary Python dependencies between packager distributions.
- **Outcome:** (e). Each packager is a distribution that depends on the packagers it extends, calls their generate step, then does its own hard-coded work. An extending packager's config **subclasses** the extended one's, so there are no duplicated sections.

#### D-034 The package config is generated output, like the spec
- **Options:** (a) generated like the spec, from input files; (b) a source file the user edits; (c) no file, resolved per command.
- **Outcome:** (a), so there is one mechanism. The config stage of `servemi package` resolves the user's `--package-config` files (separate from import's `--config`) through the precedence levels into the package run's `package-config.yaml` with an integrity block, plus `suggested-package-config.yaml` and a provenance sidecar (D-026). It never writes into an input. Every package embeds both sidecars.

#### D-035 Target environments, lock files and the `[pinned]` extra
- **Context:** Ranges in a spec can't be verified (unsolved in Python packaging), so the goal is one frozen environment per package that is known to install and run. A generated package has two uses: a **model executable** (run its CLI; must be guaranteed to work) and a **model library** (imported into an existing project, where requirements may conflict).
- **Options:** for the two uses: (a) a `[pinned]` extra on one wheel; (b) a library wheel plus isolated installers with a published constraints file; (c) two distributions (`-lib`); (d) library only, executables via deb, Docker or ROS. For ranges: claims only; edge testing; publish only tested ranges; edges in bulk CI only. For a constraints file: drop it; ship it unreferenced; publish it next to the distributables.
- **Outcome:** (a). The **target environment** is what one package config targets: a Python version selected from the spec's range, plus the arch and OS release it sets. The lock stage of `servemi package` resolves the spec's ranges into the run's `pylock.toml`, keyed by a hash of its resolution inputs; a lock with the same hash from an earlier run under `packages/<spec name>/` is reused, and `--lock <file>` takes one the user keeps (CI, teams). The lock is the only pinned artifact: the deb, Docker and `servemi package test` install from it, and the `[pinned]` extra pins every entry with `==` (`uv tool install "<pkg>[pinned]"`), while the normal dependencies are the spec's ranges. Extras carry no index, so CUDA install commands still add it. There is no constraints file; the README gives system packages as one `sudo apt install …` command (P3). Ranges are claims in the MVP, with the tested combination stated in the README; from P2 `servemi package test` also tests the edges (lowest versions on the lowest Python, highest on the highest), which local runs may skip and publishing may not.
  - **Wider ranges for the archive (P2):** the bulk tooling, and nothing user-facing, searches ranges for a short curated list of key ML libraries (e.g. torch, numpy, transformers): downward from the locked version and across the Python range, running each model's examples with uv's `--resolution lowest-direct`, capped per library. It writes the ranges that pass into the model's config file, which import reads like any other. Other libraries get the version the source states (MLflow's `requirements.txt`, HF's `transformers_version`), or the locked one, as the floor, up to the next major. Options weighed: extraction plus a range policy; this verified search; static estimation from API usage (research tools such as PyEGo, none maintained; beyond CON-5); policy now and search later. Tools for which packages a model needs (pipreqs, pigar, deptry, FawltyDeps; vermin for the minimum Python) and for deprecated usage (TorchFix, Ruff's `NPY` rules, pyright or mypy with PEP 702) don't find a floor, but may prune the search later.
- **To check in the MVP phase:** installer support for installing from `pylock.toml`.
- *Revised in the MVP phase (MVP-D-053): until ServeMI's own distributions are published, they may be built from the local source tree ServeMI is installed from, and the hash of those sources is then one more resolution input, so a lock made from older sources is not reused.*

#### D-036 `servemi package test` is a command of its own and gates publishing
- **Options:** for the test: (a) its own command, required for publishing; (b) part of `assemble`, with `--no-check`; (c) its own step, run "always" only in pipelines. Its name: `check`; `test`, matching "tested" and the package's own `test`. For packages that couldn't be tested: count only tested packages towards the success criterion; don't publish them; publish them with a label; both count and label.
- **Outcome:** (a), named `servemi package test`, and untested packages aren't published. Its input is a distributable, so it can run on other hardware than the machine that assembled it. It installs into a clean environment from the lock, runs `fetch`, then the package's own `test` where the hardware allows, and writes `test-result.yaml`, tied to the distributable's hash, into the package run. "Not tested: no <device class> hardware" is never a pass. `import-and-package` and bulk tooling always run it, and `servemi-archive` refuses a distributable without a passing result. Consequence: packages whose hardware CI lacks (CUDA without GPU runners) are built and tested locally but not published.
- **Revisit:** if that consequence blocks too many models.
  - **Revised in the MVP phase (MVP-V-011):** "not tested" also covers a test whose environment can't be created at all, such as a deb tested with no container runtime ("not tested: no container runtime"). It is never a pass either.

#### D-037 Generated source is deterministic; distributables need not be
- **Options:** (a) byte-identical source and distributables; (b) byte-deterministic source only; (c) no determinism. For what counts as the same input: the spec pins its files; an explicit list of hashed inputs; "files they reference".
- **Outcome:** (b), with the spec pinning its files. The same spec (including every file its checksums cover: code, bundled artifacts, example files), package config (including the target archive), lock and ServeMI version give byte-identical source; derived artifacts are content-addressed in the mirror. Generation reads no file the spec doesn't pin, apart from the two provenance sidecars, which it copies in verbatim and which count as inputs too. They carry machine details and timestamps, so the source hash that decides republishing leaves them out. Bulk tooling regenerates when the input hash changes and republishes only when the source hash changes, so a ServeMI upgrade doesn't republish unchanged models.

#### D-038 The deb is thin and installs the Python package at install time
- **Options:** (a) embed the wheel in the deb; (b) postinst installs the locked Python package from a package source.
- **Outcome:** (b). Postinst needs the network for dependencies and artifacts anyway. In return it must be idempotent, removal must delete the environment, and the wheel must be on its source before the deb is published. The source is configurable (an index or a wheel directory), so the deb works before ServeMI's index exists.

#### D-039 Deb environments are private
- **Context:** Inside a deb's environment only `/etc` knows the artifacts directory, so the explicit constructor (D-048) wouldn't find artifacts there.
- **Options:** accept it with a good error; make the plain constructor always read `/etc`; resolve config implicitly; mark deb environments unsupported for library use.
- **Outcome:** the last. A deb is a CLI and service install; library use goes through the Python package in the user's own environment. The environment is marked externally managed (PEP 668), with no import guard.

#### D-040 Docker is a separate wrapping tool with hard-coded package kinds
- **Options:** (a) a docker option on every packager; (b) a separate tool with hard-coded install logic per kind of package; (c) a separate tool plus an install-recipe interface on each packager.
- **Outcome:** (b). `servemi-docker` takes an assembled package and generates a Dockerfile and context, hard-coding base image and install step per kind and adding `fetch`. Packagers stay Docker-free. Its config is small and separate, an exception to D-033's superset rule because Docker containerises rather than extends.

#### D-041 Every model is also published as Docker images on Docker Hub
- **Context:** Images are the simplest way to run a model away from a matching Linux install, but they carry the weights. Docker Hub's free tier has unlimited public repositories, and pull limits fall on the puller.
- **Options:** for sharing one copy of a model's weights across its images on disk (Docker unpacks layers keyed by chain ID, so identical weights on different stacks are unpacked twice): (a) tree order base → env → artifacts → code; (b) kinds branching above the weights; (c) weights as a separate data-only image mounted at run time; (d) file- or chunk-level dedup in the store (composefs, `zstd:chunked`, Nydus). For artifact layout in images: content-addressed everywhere; name-based everywhere; by name, then read-only hash stores; decide with the sharing question.
- **Outcome:** every model is also published as images, weights included, with reproducible layers (P3). Sharing and layout are decided together (OPEN-003). Leaning: (c), then (b), with (d) as a free bonus; if per-image layers win, artifacts found by name, then in read-only content-addressed stores (an `artifact_stores` runtime setting).
- **To check in P3:** Docker image mounts; identical `--link` layers on different stacks; Podman composefs; Nydus.

#### D-042 The ROS package is a native node in its own environment
- **Context:** Routing ROS through the REST image adds an HTTP hop and a container on the robot; importing the model into ROS's Python mixes their dependencies.
- **Outcome:** a ROS 2 package (Humble, Jazzy) with a node and an interface package generated from the IO schema. It depends on the model's deb, and the node owns a serve session (D-046), so the environments never mix. REST follows the same pattern.

#### D-043 ONNX is both an import source and a packager
- **Options:** for which part of a model class is exported: an optional export hook on the class; all of `predict` or nothing; decide with the ONNX packager.
- **Outcome:** `.onnx` files can be imported. Separately, the ONNX packager tries to export tensor-only models at packaging time and generates a package that runs the export with onnxruntime, dropping the heavy framework, which matters on robots. A failed export means no ONNX package for that model, not a spec error. Which part is exported is decided with the packager in P4 (OPEN-005), leaning towards an export hook (e.g. `onnx_module() -> (torch.nn.Module, example_inputs)`) on the user's class or in the steps module importers write.

#### D-044 Conversions are packagers, not `fetch` steps
- **Context:** Converting in `fetch` would need converter libraries or hooks, a hardware-keyed cache, and an answer for fetch/run hardware mismatches, and would put the framework back on the robot.
- **Options:** (a) a user convert hook in `fetch`; (b) built-in converters in `fetch`; (c) both; (d) each conversion is its own packager, run at packaging time.
- **Outcome:** (d). `fetch` only downloads and verifies. A converting packager writes derived artifacts into the target archive's mirror (D-049); the package config pins the device and the lock the libraries; other hardware fails fast. In-process optimisation in the model's `__init__` (e.g. `torch.compile`) stays user code.

#### D-045 Packaging is one command; `import-and-package` chains everything
- **Context:** Packaging has stages that always run in order (config, lock, generate, assemble), and a test whose input is a distributable. They never run out of order.
- **Options:** (a) one command per stage (`package init`, `lock`, `generate`, `assemble`, `check`, `validate`); (b) one `servemi package` command, with the test separate; (c) one command including the test, with `--no-check`; (d) `prepare` (config and lock), `make` (generate and assemble) and the test. For chaining import and packaging: no command; one in a later phase; one in the MVP, named `build` (overloaded: wheels, Docker, CI) or `import-and-package`.
- **Outcome:** (b), and `import-and-package` in the MVP. `servemi package <packager> <spec>` runs config, lock, generate and assemble into a new package run (D-026). Committing a lock or reading the generated source needs no separate command: the run keeps `pylock.toml` and `src/`. A stale `--lock` is reported by `servemi package`; there is no `package validate`. `servemi package test` (D-036) stays separate, because it may run on other hardware or be re-run after fixing it. (c) would make local iteration slow and is close to D-036's rejected (b). `import-and-package` runs import, `servemi package` and `servemi package test`, passing `--config` to import and `--package-config` to packaging. The stages stay separate internal functions, so tests and bulk tooling can call them one at a time.

### Inference

#### D-046 Caller-owned stdio serve sessions
- **Context:** Callers that make many requests (ROS node, REST server, script) must not reload the model each time, and ROS and REST run in environments separate from the model's.
- **Options:** (a) a system daemon; (b) a caller-owned stdio process; (c) a per-model Unix-socket server, auto-started and idle-expiring; (d) one shared multi-model server.
- **Outcome:** (b). `<pkg> serve --stdio` loads once and serves framed, codec-encoded requests until stdin closes (V-007). The caller owns the lifetime: no sockets, lock files, idle timers or `ps`/`stop`. Accepted cost: two callers of one model load it twice.
- **Revisit:** if JSON over pipes becomes a bottleneck for large tensors; a shared-memory transport (D-047) would sit beside the stdio framing.

#### D-047 Our own canonical wire format, JSON first, behind a codec interface
- **Options:** (a) our own minimal format; (b) Open Inference Protocol V2; (c) our envelope with OIP-shaped tensors; (d) our format plus an OIP adapter. Naming: *codec* for the encoding and *transport* for how bytes travel, or one *transport layer* for both.
- **Outcome:** (a). One `{inputs, parameters}` → `{outputs}` format, in a single-item and a batch form (D-014), shared by the CLI, serve sessions and REST, with OpenAPI derived from the generated models. *Revised in the MVP phase (MVP-D-057):* the values inside it copy the libraries' JSON forms as a reference (numpydantic's round-trip tensors, Pandera's records, pydantic's JSON), implemented by ServeMI's own codec so that the format doesn't vary with the library versions in a model's environment; the codec is the only part that knows the wire format, and the package's Python API holds in-memory values only. An OIP adapter can be added later without touching it. Binary codecs (msgpack/CBOR, safetensors, Arrow) can follow without touching model code. Codecs and transports are separate layers: a **codec** encodes values to bytes, and a **transport** moves the bytes (stdio frames, HTTP, the CLI's stdin and files). A shared-memory transport for tensors (D-046) would be a new transport, sending references in place of data, with the codecs unchanged. Only codecs are swappable in the MVP; there is no transport interface until a second transport is built.

#### D-048 The generated package wrapper and its config class
- **Context:** A generated package needs one caller-facing API that resolves configuration and artifacts and loads the model, sharing its code path with the CLI. It is written at packaging time, because configuration and artifact locations depend on the package config (env prefix, package name, mirror URLs), which can differ between packages of one spec.
- **Options:** caller API: a `load()` function; a decorator on the user's class; a package object; a named wrapper class; a class written at import, made public. Prediction methods: (a) only the canonical `predict(inputs, parameters)`; (b) also accepting dicts, with generated `TypedDict`s; (c) a keyword-only `__call__`; (d) a named keyword method (`run`); (e) (b) and (c). Config resolution: implicit in the constructor; explicit plus `resolve_config()`; explicit plus `from_env()` (also named `from_config`, `from_config` or `load`); config required. What the explicit constructor reads: nothing at all; config but not platform locations; `artifacts_dir` required; a default baked in at install.
- **Outcome:** a **package wrapper** named after `metadata.name` (`knn-model-v2` → `KnnModelV2`; the name rules guarantee a valid identifier), the one model class a generated package exposes, next to its config class and the IO classes. Its constructor resolves runtime config, verifies the artifacts, builds `artifact_paths`, fills `device` and calls the steps module's `load`. Its only prediction methods are (a): `predict(inputs: Inputs, parameters: Params | None = None) -> Outputs` for one item and `predict_batch` with the batch forms; `Inputs`, `Params` and `Outputs` are re-exported from the package. The CLI, serve sessions and REST decode requests into the same classes and call the same methods, so no separate request method is needed. `fetch` is a classmethod (construction fails while artifacts are missing) and `test` an instance method. `KnnModelV2(**fields)` reads no config files or config env vars but resolves platform locations (XDG, `HOME`) as usual, e.g. for the default `artifacts_dir`, since loading its weights is part of building a model. `from_env(**fields)` reads the precedence levels first, as the CLI does: "environment" in the pydantic-settings sense of everything ambient, config files included, which its docstring says. Every public name carries a docstring generated from the spec (R-INT-026). The config class (`KnnModelV2Config`) is a plain pydantic model with `validate_assignment` and the same public `from_env`, and may be passed as `config=`. Request parameter defaults come only from the spec; there are no deployment-level ones.
- **Revisit:** if library users ask for keyword calls; (c) is the next step, with a rule that no input and parameter share a name.
  - **Revised in the MVP phase (MVP-D-054, MVP-D-056):** the names are the same in every package: the package wrapper is `Model` and its config class `Config`, beside `Inputs`, `Params`, `Outputs` and the batch forms, and the module name says which model it is (`import servemi_model_knn_model_v2 as knn`). A half-named API (`KnnModelV2` beside a generic `Inputs`) was inconsistent; all names carrying the model's (`KnnModelV2Inputs`) were rejected as long and repetitive, and IO classes nested on the wrapper (`KnnModelV2.Inputs`) as uncommon Python. `Model` is a plain class, not a subclass of a runtime base class: its constructor and `predict` write out their steps and call the runtime by name.

#### D-062 The spec defines the runtime's behaviour: one casting rule, strict IO classes
- **Context:** Reviewing the generated package (2026-12-02) showed a package accepting more than its spec declared: tensors cast by a rule no spec mentioned, and python-kind values converted by pydantic's lax mode (`"1"` for an `int`). A spec that is the single source of truth (principle 1) should also say how strict the package is. A first plan to make up for numpydantic's gaps put a series of pre-validation steps into the generated code and the spec, which was rejected (MVP-D-057).
- **Options:** (a) document the libraries' behaviour as the format's; (b) one spec field for the whole IO, `io.casting: safe | exact`, with strict classes otherwise; (c) a casting field per tensor and table; (d) (b) plus per-field overrides.
- **Outcome:** (b). Nothing a package accepts beyond the exact declared form is left unstated (principle 13, CON-10). `safe`, the default, casts tensors and table columns where numpy calls it safe, except that a bool never becomes a number, as in the spec's JSON Schema (*revised in the MVP phase*, MVP-D-057), and accepts lists for arrays; `exact` casts nothing. The IO classes are strict for python-kind values under both rules. Casting happens in the IO classes' own check at the boundary, not in the steps module (D-027 unchanged), and the rule is visible on each generated field. Most models keep `safe`; one that needs `exact` writes its callers' values exactly.
- **Revisit:** if a model needs different rules for different fields; then (d), which breaks no spec.

#### D-063 Every name a package derives from its package name is prefixed `servemi-model-`
- **Context:** the review of the generated package (2026-12-02) found that a package named after its model (`knn-model`) says nothing about being a ServeMI package, and can clash with a PyPI project, an importable module, a command on `$PATH` or an Ubuntu package, or with ServeMI's own distributions (`servemi-spec` for a model called `spec`). Explicitness is a design principle (principle 14).
- **Options:** (a) no prefix, a packaging-time clash check and installs pinned to ServeMI's index; (b) `servemi-model-` on every derived name; (c) a prefixed distribution inside a PEP 420 namespace package (`servemi_models.knn_model`; a stray `__init__.py` breaks every model); (d) the prefix on registry and system names only, bare import and command (the `scikit-learn`/`sklearn` mismatch); a short `smim-` prefix (can't clash with `servemi-*`, but opaque).
- **Outcome:** (b). The distribution (`servemi-model-knn-model`), the import name (`servemi_model_knn_model`), the command (`/usr/bin/servemi-model-knn-model`), the deb, `/opt/…`, `/etc/…`, `~/.config/…` and `$XDG_CACHE_HOME/…` all carry the prefix, and so does the REST deb (`servemi-model-knn-model-rest`). `package.name` in the package config stays the bare name (by default the spec's name) and the prefix is always added, so no package drops it by accident. The environment prefix is unchanged (`KNN_MODEL__…`). ServeMI never ships a distribution of its own starting with `servemi-model-`. A model named `servemi` would get ServeMI's own environment prefix `SERVEMI`: the package config rejects it, and the model needs another `package.env_prefix`.
- **Rejected:** forcing ServeMI's index in every install command (only addresses squatting on PyPI, which matters once ServeMI is well known; revisit then).
- **Revisit:** when ServeMI is well known, for the index; P3 shows the alias import in generated examples (`import servemi_model_knn_model as knn_model`).

#### D-064 Each importer and packager is a command named after its distribution; `servemi` dispatches
- **Context:** the review of the generated package (2026-12-02) found the command line inconsistent: the importer was a positional word (`servemi import python`) while the packager was an option (`--packager python`), `import-and-package` didn't say which positional was which, and no command matched a distribution a user installs.
- **Options:** (a) one `servemi` command, made consistent (the packager a positional word); (b) one command per distribution and no umbrella (no overview, no install hint, chaining left to the user); (c) (b) plus `servemi` as a thin git-style front end; (d) per-distribution commands chained by a pipe, with no `import-and-package` (stdout becomes a stable interface; errors mid-pipe are harder to read).
- **Outcome:** (c). `servemi-import-python`, `servemi-import-mlflow`, `servemi-package-python`, `servemi-package-deb` and `servemi-package-rest` each work alone and from other tools, next to `servemi-archive`. `servemi import <importer> …` and `servemi package <packager> …` run the same commands, found through the fixed first-party tables (D-006: no search of `$PATH`, no plugin interface), and a missing tool names the distribution to install. `servemi import-and-package <importer> <packager> <model>` names the importer, then the packager, then the model. `servemi package test <file>` stays one shared command: it calls each packager's `install`. The pure-Python importer ships in `servemi-cli`, which provides its command `servemi-import-python`; moving it into its own distribution would end `uv tool install servemi-cli` giving a working importer (R-INST-001; *revised in the MVP phase*: the distribution is `servemi-cli`, D-065).
- **Revisit:** if the pure-Python importer becomes a distribution of its own.

### Artifacts and repositories

#### D-049 Artifacts: an explicit list, an explicit `fetch`, upstream then the archive mirror
- **Context:** Model files are large, PyPI has size limits, self-hosting costs money, robots must run offline, and upstream hosts can break.
- **Options:** getting artifacts: download on first use; bundle in the package; a separate weights package; per-packager behaviour; upstream references plus an explicit `fetch`; letting a source library download (e.g. `from_pretrained`). Fallbacks: upstream only; a redirect proxy; a backup mirror; a proxy with a mirror; a mirror plus sources users add. Bundled and derived artifacts: sources per kind; a `bundled` source copied by `fetch`; a generic ordered source list. Source types: pinned URLs; an `hf://` shorthand; URL schemes with `https` first. On disk: per-package directories; a shared per-user store; a system store; one namespace under ServeMI.
- **Outcome:** an explicit per-file list in the spec (name, upstream URL pinned to a revision, checksum, size) and an explicit `fetch`; only that gives offline runs, verify-before-load, a `fetch` without the framework, and one mechanism for every source. At run time a package only verifies. Sources are URLs by scheme (`https://` and local in the MVP, others later without changing the format); an HF file is a plain `resolve/<commit>` URL. One source rule: **upstream if there is one, then the archive's mirror** (`artifacts/sha256/<hash>`), with users' `artifact_sources` first and every fallback logged. **Derived** artifacts are written at packaging time into the target archive's mirror and have only the mirror; **bundled** artifacts ship as package data and have no sources. The package config's `archive` field names the **target archive**, by default the local file archive (like a local MLflow store); its mirror URL is fixed at generation, so publishing elsewhere means regenerating. Packaging writes only derived files into the mirror; publishing copies upstream files in. On disk, each package uses its own namespace, `$XDG_CACHE_HOME/<pkg>/<version>/` next to `~/.config/<pkg>/`, and artifacts are found by name; shared weight stores aren't worth it on a user machine.
  - **Revised in the MVP phase (MVP-D-008):** development MLflow tracking servers serve artifacts over `http://localhost`. Options: reject them; treat loopback `http://` as a development source, like `file://`; accept any `http://`. Outcome: loopback `http://` is a development source: `fetch` accepts it, packages using it are marked for development only, and the archive refuses them.
  - **Revised in the MVP phase (success test):** a transient error from a source (HTTP 429 or 5xx, a timeout, a reset connection) failed an import and would fail a `fetch` outright; one 502 from a public MLflow server did. Both retry such errors a few times with backoff before moving to the next source or failing; planned for P2 (§2.6), the details in the P2 phase documents.

#### D-050 `servemi-archive`: a static layout and one opinionated server
- **Options:** (a) the layout and a publish command; (b) (a) plus one opinionated HTTP server; (c) existing servers in a compose file; (d) no archive tool in the MVP. Reviewed and not adopted as servers, since they add little over static files: pypiserver, devpi, MinIO/Garage, `registry:2`. aptly or reprepro may still build the static apt repository (D-052).
- **Outcome:** (b), minimal: a static layout (`simple/`, `apt/`, `artifacts/sha256/`), published into by `servemi-archive`, reached through `file://` locally, with one opinionated server (e.g. nginx through compose). The layout is also a library `servemi` uses to write derived artifacts. It refuses to publish a distributable without a passing test result for its hash. It is a separate package because its audience runs the hosting. It may be rough in the MVP (e.g. an unsigned local apt repository). The production host is open (OPEN-002). *Revised in the MVP phase: P2 starts with the hosted index and mirror, before the bulk work, so generated packages install from a hosted index instead of local paths; OPEN-002 is answered first in P2.*

#### D-051 Licences are extracted with their evidence and reviewed before publishing
- **Options:** (a) automated licence classification; (b) manual review by the repository maintainer; (c) both, automation as a pre-filter. For a licence the source states: a suggestion only; extracted, with its evidence recorded.
- **Outcome:** (c). A licence the source declares as an SPDX id in structured metadata (HF's `license:`, timm's pretrained config, a GitHub repository's detected licence) is extracted like any other fact, and its evidence (source, file, revision, the exact text read, and any `LICENSE` file found) goes into the provenance sidecar. A licence only guessed from free text is a suggestion. Everything on ServeMI-run repositories is redistribution, so the repository maintainer reviews each package before it is published, including whether its artifacts may be mirrored. The bulk tooling shows each licence with its evidence and the artifact sources side by side, and publishes only reviewed models.

#### D-052 Debian packages are served from a self-built static apt repository
- **Options:** (a) a Launchpad PPA; (b) a self-built, GPG-signed static repo (`aptly`/`reprepro`); (c) a hosted package service; (d) bare `.deb` files on GitHub Releases.
- **Outcome:** (b), with (c) as the fallback. A PPA is unfriendly to bulk-generated packages, and (d) can't resolve `Depends:`.

#### D-053 MVP scope: two importers and three packages
- **Context:** A Python-only MVP would not show that one spec yields several packages.
- **Options:** scope: Python only; add MLflow import, deb, REST and composition. Deb source before the index: the index in the MVP; a configurable source; an embedded wheel. MLflow artifacts: an `mlflow://` source; the model's files by URL; local only. MLflow loading: `mlflow.pyfunc` in the generated class; native loaders per flavour.
- **Outcome:** MLflow, deb, REST and composition, kept small: noble amd64 debs only, a configurable deb source, MLflow files by URL as one artifact group (reachable without auth for now), loaded with `mlflow.pyfunc`, so `mlflow` is a normal dependency. MLflow's ColSpec signatures bring the table kind into the MVP (D-015). Accepted cost: a roughly doubled MVP.

### Documentation conventions

#### D-054 Requirement IDs: `R-` prefix and functional sub-prefixes
- **Options:** (a) number ranges per group; (b) sub-prefixes under FUNC (`R-FUNC-PKG-001`); (c) groups as areas (`R-PKG-001`); (d) a one-letter marker (`R-F-PKG-001`); (e) full IDs in tables, short forms in prose.
- **Outcome:** (b). Groups never run out of numbers and the ID names its group. Citations use the full ID; a bare group prefix cites the group. IDs are never reused or renumbered; a dropped requirement keeps a struck-through row, and one moved to another group gets a new ID ([CONTRIBUTING.md](../CONTRIBUTING.md#ids-and-open-questions)).

#### D-055 SRS references list only what requirements rely on; headings name their ID prefix
- **Outcome:** SRS §1.4 lists project documents, standards, key dependencies and prior art, each with the IDs that rely on it, and nothing else. Every §3 heading that holds requirements names its prefix, e.g. "3.3.2 Security (R-SEC)".

#### D-056 YAML style in docs: blocks for fields, inline for values
- **Options:** (a) no convention; (b) the style everywhere, including the files ServeMI writes; (c) in docs and the sidecar only; (d) in docs only.
- **Outcome:** (c). Nested blocks are schema fields; values (scalars, lists, data-keyed maps) are inline. Files ServeMI writes for people (`spec.yaml`, suggested configs) are plain block YAML. The loader treats both styles the same.
- **Revisit:** when the per-level sidecar is built (P3).

#### D-057 The spec reference is generated from the spec schema, from P3
- **Context:** the spec schema's pydantic models are the only definition of the spec, and independent packager authors and porters need a complete field reference. Writing that reference by hand duplicates the models and drifts from them.
- **Options:** (a) hand-written reference only (R-MAINT-002); (b) generate it in the MVP; (c) generate it in P2, when public repositories bring outside readers; (d) generate it in P3, with the flag reference (R-INT-005), which is derived from the same models.
- **Outcome:** (d). In the MVP the spec schema is still settling and the only readers are ServeMI's own developers, so the hand-written docs with examples suffice. In P3 the flag reference is built from the spec schema anyway, and both references come from one generator. Exporting the spec schema itself as JSON Schema is not required.
- **Revisit:** if independent packager authors appear before P3, or if editors need a JSON Schema for `spec.yaml`.

#### D-058 Documents follow the project template's workflow, checked by an LLM on commit and merge
- **Context:** ServeMI's documentation workflow was copied into the author's project template (`my-cookiecutter`), which then moved the branch documents from feature branches to phases and added checks that development sticks to the documents.
- **Options:** for the documents: (a) a requirements and design pair per feature branch; (b) one pair per phase branch, with feature branches implementation only; (c) keep (a) and add only the checks. For adherence: review only; LLM checks in git hooks.
- **Outcome:** (b), with the LLM checks. CONTRIBUTING.md holds the template's standard workflow unchanged, and ServeMI's own rules go in its last section. Phases get `docs/branches/<phase>_requirements.md` and `<phase>_design.md`; feature branches have no documents, but what they settle goes into their phase's documents in the same branch. The template's git hooks (`scripts/git-hooks/`, turned on by `make hooks`) have an LLM check each document the first time it is committed finished, and each merge into a phase branch or `main` against the vision and that phase's documents. Claude Code is denied `--no-verify` and changes to `core.hooksPath`.
- **Revisit:** whenever the template's workflow changes; copy it again rather than diverging.
  - **Revised in the MVP phase (MVP-D-024):** the requirements and design documents' examples are illustrative, so the doc snippets that must run in CI (R-MAINT-003) are those of the user documentation. Options weighed: running every snippet under `docs/`; excluding the planning documents; separate user docs in `docs/guide/`.

### Versioning

#### D-059 The spec version is "0" while ServeMI is 0.x
- **Context:** The spec version equals ServeMI's major version (R-FUNC-SPEC-003), and the first releases are 0.x while the spec schema still moves (D-021). Added in the MVP phase (MVP-D-026).
- **Options:** (a) spec version `"0"` during 0.x, with 0.x minors free to change it incompatibly, as SemVer allows; (b) release the MVP as 1.0.0; (c) `"1"` through 0.x and 1.x; (d) a spec version independent of ServeMI's.
- **Outcome:** (a). The rule stays one rule; 1.0 brings `"1"` and a re-import, which is cheap because specs are generated output.
- **Revisit:** at ServeMI 1.0.

#### D-060 Call examples are on the callables
- **Context:** R-INT-026 asked every documented object, `Inputs`, `Params` and `Outputs` included, for a call example. Added in the MVP phase (MVP-D-038).
- **Options:** (a) an example on every object; (b) examples on the callables only; classes show their fields.
- **Outcome:** (b). A class is not called, and an example that only validates a request repeats the callables' one. The example is the first spec example without a file reference, since a file reference is no literal to show.
- **Revisit:** if users ask for examples on the classes.

#### D-065 ServeMI's CLI distribution is `servemi-cli`
- **Context:** At the MVP's first release, PyPI refused the name `servemi` as too similar to an existing project: its check folds `i` and `l` together, so `servemi` collides with `serveml`, a serving tool last released in 2020. The other distribution names (`servemi-spec`, …) were free. Added in the MVP phase (MVP-D-070).
- **Options:** (a) publish the CLI distribution under another name, keeping its command and import name `servemi`; (b) ask PyPI's admins for the name under PEP 541 (abandoned projects), a long queue with no promised outcome; (c) rename the whole project.
- **Outcome:** (a), as `servemi-cli`: `uv tool install servemi-cli` gives the `servemi` command, as `scikit-learn` gives `sklearn`. (c) would rename the domain, the repository, every distribution and the generated packages' `servemi-model-` prefix for one asymmetry.
- **The first upload:** PyPI accepts only one pending trusted publisher per repository, workflow and environment, and `release.yml` publishes every distribution from one job, so 0.1.0 is uploaded by hand to create the projects; each then trusts `release.yml`, which publishes every later release (R-BUILD-001; options in MVP-D-070).
- **Revisit:** if `servemi` becomes available on PyPI.

## 5. Appendixes

None. Open questions are listed in the [SRS appendix](vision_requirements.md#appendix-a-open-questions).
