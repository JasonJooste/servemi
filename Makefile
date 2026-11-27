# ServeMI: turns ML models into ready-to-use packages from one complete spec.
#
# Requirements and design: docs/vision_requirements.md, docs/vision_design.md; the workflow is in
# CONTRIBUTING.md; the user guide is in docs/guide/.
#
#   make dev           build the development environment (.venv) with every distribution and
#                      the dev tools, from uv.lock; needs uv
#   make hooks         turn on the git hooks that have an LLM check the documents
#                      (CONTRIBUTING.md, "Automatic checks"); run once in every clone
#   make docs          regenerate the generated guide pages, then build the site into site/
#   make docs-gen      regenerate the generated guide pages (the settings reference)
#   make docs-check    fail if a generated page is out of date
#   make docs-serve    serve the guide locally with live reload
#   make docs-test     run the guide's code blocks (Sybil); needs uv and the network

UV ?= uv
PYTHON ?= .venv/bin/python
MKDOCS ?= .venv/bin/mkdocs

.PHONY: dev hooks docs docs-gen docs-check docs-serve docs-test

# The workspace's single environment: every distribution, editable, and the dev group. `--locked`
# fails instead of changing uv.lock when pyproject.toml and the lock disagree.
dev:
	$(UV) sync --all-packages --locked

# Turn on the document checks in scripts/git-hooks/. Needs running once in
# every clone. No fast-forward merges: they skip the merge hook. Pulls still fast-forward.
hooks:
	git config core.hooksPath scripts/git-hooks
	git config merge.ff false
	git config pull.ff true

# The settings reference is generated from the settings modules (design MVP-D-038).
docs-gen:
	$(PYTHON) scripts/gen_docs.py

docs-check:
	$(PYTHON) scripts/gen_docs.py --check

docs: docs-gen
	NO_MKDOCS_2_WARNING=1 $(MKDOCS) build --strict

docs-serve: docs-gen
	NO_MKDOCS_2_WARNING=1 $(MKDOCS) serve

docs-test:
	$(PYTHON) -m pytest docs/guide -p no:cacheprovider
