# Changelog

All notable changes to ServeMI are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project follows
[Semantic Versioning](https://semver.org/): every distribution has the same version, and the spec
version is `"0"` while ServeMI is 0.x.

## [0.1.0] - 2026-12-07

The MVP: a model goes in, a package comes out.

### Added

- `servemi-cli`, the distribution of the `servemi` command (`uv tool install servemi-cli`).
- `servemi import` (a pure-Python importer and `servemi-import-mlflow`), `servemi spec validate`,
  `servemi package` and `servemi package test`, `servemi import-and-package`.
- Packagers: `python` (a wheel with a generated CLI, Python API, serve sessions and docstrings),
  `deb` (a Debian package for Ubuntu 24.04 with its own interpreter) and `rest` (a FastAPI server in
  its own deb).
- `servemi-archive`: publish tested wheels and debs to a local archive (a PEP 503 index, an unsigned
  apt repository and a mirror of the artifacts) and serve it.
- The wire format, version `"1"`, and its documentation; the user guide under `docs/guide/`.
