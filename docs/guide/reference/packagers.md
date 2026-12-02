# The packagers

`servemi package <packager> <spec>` takes one of three packagers; each includes the one before. Each is also a command named after its distribution: `servemi-package-python <spec>`, `servemi-package-deb <spec>` and `servemi-package-rest <spec>` do the same as `servemi package python <spec>` and so on.

Every name a package derives from its package name (`package.name`, by default the spec's name) starts with `servemi-model-`: the model `knn-model` is the distribution `servemi-model-knn-model`, the module `servemi_model_knn_model` and the command `servemi-model-knn-model`, and the REST deb is `servemi-model-knn-model-rest`. So a package says what it is, and its names can't clash with PyPI projects, commands or ServeMI's own distributions. `<package>` below is that full name.

| Packager | Makes | Needs |
|----------|-------|-------|
| `python` | a wheel (`<package>-<version>-py3-none-any.whl`) | `uv` |
| `deb` | the wheel and `<package>_<version>_amd64.deb` for Ubuntu 24.04 (noble) | `dpkg-deb` |
| `rest` | the wheel, the deb and `<package>-rest_<version>_amd64.deb`, an HTTP server | `dpkg-deb` |

`servemi package test <file>` tests a wheel in a new environment and a deb in an Ubuntu container
(docker or podman); the REST deb is tested with both debs installed and the examples sent over HTTP.
Without a container runtime a deb is *not tested* (exit 4).

## The REST server

`<package>-rest` listens on `127.0.0.1:8000` and has **no authentication**: anything that can reach it
can use the model. Its routes:

| Route | Does |
|-------|------|
| `POST /predict` | one item, in the [wire format](wire-format.md) |
| `POST /predict_batch` | a batch |
| `GET /health` | 200 once the model is loaded, 503 while it loads |
| `GET /metadata` | what `<package> --version` prints, as JSON |
| `GET /openapi.json` | the OpenAPI document, with the spec's schemas |

The deb installs a systemd unit and does not enable it: `sudo systemctl enable --now <package>-rest`.
Requests are handled one at a time. Its [config](config.md) are `host`, `port`, `model_command`
and the log config.
