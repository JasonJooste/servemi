# ServeMI: turns ML models into ready-to-use packages from one complete spec.
#
# There is no code yet: the project is at the requirements and design stage
# (docs/vision_requirements.md, docs/vision_design.md; workflow in CONTRIBUTING.md).
#
#   make hooks    turn on the git hooks that have an LLM check the documents
#                 (CONTRIBUTING.md, "Automatic checks"); run once in every clone

.PHONY: hooks

# Turn on the document checks in scripts/git-hooks/. Needs running once in
# every clone. No fast-forward merges: they skip the merge hook. Pulls still fast-forward.
hooks:
	git config core.hooksPath scripts/git-hooks
	git config merge.ff false
	git config pull.ff true
