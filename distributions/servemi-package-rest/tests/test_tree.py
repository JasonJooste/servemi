"""The REST deb's tree and the lock it asks for (MVP-V-015)."""

from __future__ import annotations

import subprocess
from pathlib import Path

from servemi_package_rest import PACKAGER, RestPackager
from servemi_package_rest.tree import build_deb, rest_dependencies
from servemi_spec.names import distribution_name


def tree_of(generate_rest, workspaces, corpus="knn-model"):
    spec, config, out = generate_rest(workspaces(corpus))
    return spec, config, out / "rest"


def test_the_packager_extends_the_deb_packager():
    from servemi_package_deb import DebPackager

    assert issubclass(PACKAGER, DebPackager) and RestPackager.name == "rest"


def test_the_server_has_its_own_lock_without_the_models_dependencies(workspaces, generate_rest):
    from servemi_package_python import PythonPackager

    spec, config, _ = tree_of(generate_rest, workspaces)
    model, server = PACKAGER().lock_requests(spec, config)
    assert (model.filename, server.filename) == ("pylock.toml", "pylock.rest.toml")
    assert list(model.dependencies) == list(PythonPackager().lock_requests(spec, config)[0].dependencies)
    assert "fastapi>=0.115" in server.dependencies and "uvicorn>=0.32" in server.dependencies
    assert not set(spec.environment.dependencies) & set(server.dependencies)
    assert list(server.dependencies) == rest_dependencies(spec)
    assert not any(d.startswith("numpydantic") for d in server.dependencies)


def test_the_tree_holds_the_app_the_lock_and_a_disabled_service(workspaces, generate_rest):
    _, config, tree = tree_of(generate_rest, workspaces)
    rest = distribution_name(config.rest.name)
    app = tree / "opt" / rest / "app"
    names = {p.name for p in app.iterdir()}
    assert {"__init__.py", "__main__.py", "app.py", "session.py", "_schema.py", "_config.py"} <= names
    assert not names & {"_yamlconf.py", "_wire.py", "_wire_tensor.py", "_codec_json.py"}
    assert (tree / "opt" / rest / "share" / "pylock.rest.toml").is_file()
    unit = (tree / "usr/lib/systemd/system" / f"{rest}.service").read_text()
    assert f"ExecStart=/usr/bin/{rest}" in unit and "WantedBy=multi-user.target" in unit
    for script in ("postinst", "prerm", "postrm"):
        text = (tree / "DEBIAN" / script).read_text()
        assert "systemctl" not in text and "deb-systemd" not in text  # installed, never enabled


def test_the_rest_deb_depends_on_the_model_deb_at_its_version(workspaces, generate_rest):
    _, config, tree = tree_of(generate_rest, workspaces)
    control = (tree / "DEBIAN" / "control").read_text()
    assert f"Package: {distribution_name(config.rest.name)}\n" in control
    assert (
        f"Depends: {distribution_name(config.package.name)} (= {config.package.version}), ca-certificates, curl\n"
        in control
    )
    assert "no authentication" in control and "systemctl enable --now" in control


def test_the_readme_and_description_say_there_is_no_authentication(workspaces, generate_rest):
    _, config, tree = tree_of(generate_rest, workspaces)
    readme = (tree / "usr/share/doc" / distribution_name(config.rest.name) / "README.md").read_text()
    assert "**There is no authentication.**" in readme and "127.0.0.1:8000" in readme
    assert f"sudo systemctl enable --now {distribution_name(config.rest.name)}" in readme


def test_the_server_lists_a_model_with_python_only_io_without_numpy(workspaces, generate_rest):
    spec, _, _ = tree_of(generate_rest, workspaces, "minimal")
    assert not any(d.startswith(("numpy", "pandas", "pandera")) for d in rest_dependencies(spec))


def test_the_deb_is_built_and_reproducible(workspaces, generate_rest, tmp_path):
    _, config, tree = tree_of(generate_rest, workspaces)
    first = build_deb(tree, tmp_path / "one")
    second = build_deb(tree, tmp_path / "two")
    assert first.read_bytes() == second.read_bytes() and first.name.startswith(
        f"{distribution_name(config.rest.name)}_"
    )
    fields = subprocess.run(["dpkg-deb", "--field", str(first), "Depends"], capture_output=True, text=True)
    assert config.package.name in fields.stdout


def test_no_runtime_file_of_the_app_is_missing_an_spdx_header(workspaces, generate_rest):
    _, config, tree = tree_of(generate_rest, workspaces)
    app: Path = tree / "opt" / distribution_name(config.rest.name) / "app"
    for name in ("app.py", "session.py"):
        assert "SPDX-License-Identifier: MIT-0" in (app / name).read_text().splitlines()[0]


def test_the_rendered_files_of_the_app_pass_the_generated_code_checks(workspaces, generate_rest):
    import shutil
    import sys

    _, config, tree = tree_of(generate_rest, workspaces)
    app = tree / "opt" / distribution_name(config.rest.name) / "app"
    files = [str(app / name) for name in ("__init__.py", "__main__.py", "_schema.py", "_config.py")]
    config = Path(__file__).parents[3] / "tests" / "e2e" / "ruff-generated.toml"
    ruff = shutil.which("ruff") or str(Path(sys.executable).with_name("ruff"))
    for args in (["check"], ["format", "--check", "--diff"]):
        done = subprocess.run(
            [ruff, *args, "--config", str(config), "--no-cache", *files],
            capture_output=True,
            text=True,
            check=False,
        )
        assert done.returncode == 0, done.stdout + done.stderr
