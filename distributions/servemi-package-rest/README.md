# servemi-package-rest

The REST packager of ServeMI (`servemi package rest <spec>`, or `servemi-package-rest <spec>`). It builds everything the Debian
packager builds, and a second deb, `<package>-rest`, that depends on the model's deb: a FastAPI
server in its own private interpreter that drives the model through a serve session. It has no
authentication and listens on `127.0.0.1:8000` by default.

Testing the REST deb needs a container runtime (docker or podman).
