# ServeMI

ServeMI (*Serve Model Inference*) turns ML models into ready-to-use packages (Python, Debian, REST, ROS, …) from one complete, declarative spec. The MVP (two importers, three packagers, a local archive) is built and merged; later phases are planned in `docs/`.

## Layout
- `docs/`: the vision SRS and SDD (`vision_requirements.md`, `vision_design.md`), one requirements and design pair per phase in `docs/branches/` (`<phase>_requirements.md`, `<phase>_design.md`), and the vendored templates in `docs/des_req_templates/`.
- `distributions/`: one directory per distribution of the uv workspace (`servemi-spec`, `servemi`, `servemi-inference-runtime`, the importers, the packagers, `servemi-archive`), each with its `tests/`.
- `tests/e2e/` (end-to-end suites, real `servemi` and `uv`, the network) and `tests/reference/` (the reference MLflow models).
- `docs/guide/`: the user guide, its snippets run as tests (Sybil).
- `scripts/git-hooks/`: the document checks (see below), turned on by `make hooks`.

## Requirements, design and branches
`CONTRIBUTING.md` is the standard workflow, shared by every project made from the template: follow it. In short: branches are `main` → `<phase>` → `<phase>-<feature>`, and plans nest two levels: the vision on `main`, and one requirements and design pair per phase, written before the code, that cites the vision by ID, only adds detail, and also tracks the phase's progress (status line), what was decided against (design decisions) and how it's verified (SRS §4). Feature branches are implementation only: no documents of their own, but what they settle goes into the phase documents in the same branch. The vision, the phase documents and the code never contradict each other (fix one before merging); requirement and decision IDs are never reused. Don't edit the standard sections of `CONTRIBUTING.md`; project-specific rules go in its last section. Git hooks have an LLM check the documents on commit and merge (`scripts/git-hooks/`): when one fails, fix what it reports, and never skip the check (`--no-verify`) or change the hooks setup; whether to skip is the user's call.

## Conventions
- Files copied verbatim into generated packages (Jinja templates, the REST app files, the MLflow steps module; the runtime library is MIT) are MIT-0, with an `SPDX-License-Identifier: MIT-0` header (CONTRIBUTING.md, "Licensing of copied files").
