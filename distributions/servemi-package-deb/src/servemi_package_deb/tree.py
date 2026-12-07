"""The package tree of a deb and its ``dpkg-deb`` build (MVP-V-014)."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from packaging.version import Version

from servemi.errors import EXIT_ENVIRONMENT, ServemiError
from servemi.package_config import DebConfig
from servemi_spec.names import distribution_name

__all__ = [
    "EPOCH",
    "UV_SHA256",
    "UV_VERSION",
    "build_deb",
    "deb_filename",
    "deb_version",
    "description_field",
    "environment",
    "write_file",
    "write_tree",
]

TEMPLATES = Path(__file__).parent / "templates"
UV_VERSION = "0.13.10"  # the uv release postinst downloads (MVP-D-020)
UV_SHA256 = "bf65ac1a0af10f92c522d91ac096c7c0a39657647b155577e7836c2cbbb4526c"  # its linux x86_64 archive
EPOCH = "315532800"  # 1980-01-01: file times are clamped to it, so a deb is reproducible
INTERFACES = (
    "Supported interfaces: the command line (predict, serve --stdio, fetch, test) and its serve\n"
    "sessions. The private interpreter under {root}/python is not for installing packages into;\n"
    "to use the model from Python, install the Python package (the wheel) into your own environment."
)


def deb_version(version: str) -> str:
    """The Debian version of a PEP 440 one: pre-releases sort before the release as ``~rc1``."""
    parsed = Version(version)
    text = ".".join(str(part) for part in parsed.release)
    if parsed.pre:
        text += f"~{parsed.pre[0]}{parsed.pre[1]}"
    if parsed.dev is not None:
        text += f"~dev{parsed.dev}"
    if parsed.post is not None:
        text += f"+post{parsed.post}"
    return text


def deb_filename(package: str, version: str) -> str:
    return f"{package}_{deb_version(version)}_amd64.deb"


def environment(*more: Path) -> Environment:
    """The Jinja environment of this distribution's templates (and of ``more``, which may include them)."""
    return Environment(
        loader=FileSystemLoader([*more, TEMPLATES]),
        undefined=StrictUndefined,
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
        autoescape=False,
    )


def description_field(summary: str, interfaces: str) -> str:
    lines = [line.rstrip() for line in summary.strip().splitlines()]
    head = (lines[0] if lines else "a model").strip()[:78]
    body = [*lines[1:], "", *interfaces.splitlines()]
    return "\n".join([head, *((" " + line) if line.strip() else " ." for line in body)])


def write_file(path: Path, text: str | bytes, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    path.chmod(mode)


def write_tree(
    tree: Path,
    *,
    config: DebConfig,
    lock: Path,
    readme: Path,
    description: str,
    license: str,
    authors: list[str],
    source: str | None,
    python: str,
) -> None:
    """Write the package tree into ``tree`` (an empty or missing directory)."""
    if tree.exists():
        shutil.rmtree(tree)
    package = distribution_name(config.package.name)
    root = config.deb.install_root
    env = environment()
    common = {
        "package": package,
        "version": config.package.version,
        "root": root,
        "lock_file": "pylock.toml",
        "hint": (
            f"To use the model from Python, install the {package} Python package (the wheel) into an "
            f"environment of your own; {package} supports its command line and serve sessions only."
        ),
    }
    sources = config.deb.package_source
    wheels = (sources.wheels or "").removeprefix("file://")
    write_file(tree / "DEBIAN" / "postinst", env.get_template("postinst.j2").render(**common), 0o755)
    write_file(tree / "DEBIAN" / "prerm", env.get_template("prerm.j2").render(**common), 0o755)
    write_file(tree / "DEBIAN" / "postrm", env.get_template("postrm.j2").render(**common), 0o755)
    write_file(
        tree / root.lstrip("/") / "share" / "install.env",
        env.get_template("install.env.j2").render(
            uv_version=UV_VERSION,
            uv_sha256=UV_SHA256,
            python=python,
            index=sources.index or "",
            wheels=wheels,
        ),
    )
    write_file(tree / root.lstrip("/") / "share" / "pylock.toml", lock.read_bytes())
    doc = tree / "usr" / "share" / "doc" / package
    write_file(doc / "README.md", readme.read_bytes())
    write_file(
        doc / "copyright",
        env.get_template("copyright.j2").render(
            package=package, license=license, authors=authors or [package], source=source
        ),
    )
    size = sum(f.stat().st_size for f in tree.rglob("*") if f.is_file() and "DEBIAN" not in f.parts)
    control = {
        "Package": package,
        "Version": deb_version(config.package.version),
        "Architecture": config.deb.arch,
        "Maintainer": config.deb.maintainer,
        "Section": "science",
        "Priority": "optional",
        "Installed-Size": str(-(-size // 1024)),
        "Depends": "ca-certificates, curl",
        "Description": description_field(description, INTERFACES.format(root=root)),
    }
    write_file(tree / "DEBIAN" / "control", "".join(f"{k}: {v}\n" for k, v in control.items()))
    for directory in [tree, *(p for p in tree.rglob("*") if p.is_dir())]:
        directory.chmod(0o755)


def build_deb(tree: Path, dist: Path) -> Path:
    """``dpkg-deb --build --root-owner-group``, reproducible: file times are clamped to the epoch."""
    control = dict(
        line.split(": ", 1)
        for line in (tree / "DEBIAN" / "control").read_text("utf-8").splitlines()
        if ": " in line
    )
    target = dist / f"{control['Package']}_{control['Version']}_{control['Architecture']}.deb"
    dist.mkdir(parents=True, exist_ok=True)
    env: dict[str, Any] = {**os.environ, "SOURCE_DATE_EPOCH": EPOCH}
    command = ["dpkg-deb", "--build", "--root-owner-group", "-Zxz", str(tree), str(target)]
    try:
        done = subprocess.run(command, env=env, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        raise ServemiError(
            "dpkg-deb is not installed; building a deb needs it", exit_code=EXIT_ENVIRONMENT
        ) from None
    if done.returncode != 0:
        raise ServemiError(f"dpkg-deb failed: {done.stderr.strip()}", exit_code=EXIT_ENVIRONMENT)
    return target
