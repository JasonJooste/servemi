# servemi-package-deb

The Debian packager of ServeMI (`servemi package deb <spec>`, or `servemi-package-deb <spec>`). It generates the Python package
of `servemi-package-python`, builds its wheel, and builds a `.deb` for Ubuntu noble on amd64 that
installs the model's lock into a private interpreter under `/opt/<package>/`.

Testing a deb needs a container runtime (docker or podman); without one the result is "not tested".
