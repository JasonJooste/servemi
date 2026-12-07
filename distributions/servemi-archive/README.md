# servemi-archive

The archive of ServeMI packages: a static layout (`simple/` for wheels, `apt/` for debs, `artifacts/sha256/`
for the mirror of every upstream artifact) that `servemi-archive publish` writes into and `servemi-archive serve`
serves. It refuses a distributable without a passing `test-result.yaml` for its hash.
