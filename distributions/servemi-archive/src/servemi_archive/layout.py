"""The archive's static layout (MVP-V-016, vision D-050)::

<archive>/simple/index.html, simple/<pkg>/index.html, simple/<pkg>/<wheel>     PEP 503
<archive>/apt/...                                                              flat apt repository
<archive>/artifacts/sha256/<hash>                                              the mirror
<archive>/results/<distributable>.test-result.yaml                             what allowed publishing
"""

from __future__ import annotations

import datetime
import gzip
import hashlib
import html
import re
import shutil
import subprocess
import zipfile
from dataclasses import dataclass
from pathlib import Path

__all__ = ["Archive", "WheelInfo", "normalize", "sha256_of", "wheel_info"]

_NAME = re.compile(r"[-_.]+")


def normalize(name: str) -> str:
    """The PEP 503 normalised name."""
    return _NAME.sub("-", name).lower()


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


@dataclass(frozen=True)
class WheelInfo:
    name: str
    version: str
    requires_python: str | None


def wheel_info(wheel: Path) -> WheelInfo:
    """The name, version and ``Requires-Python`` of a wheel, from its ``METADATA``."""
    with zipfile.ZipFile(wheel) as archive:
        names = [n for n in archive.namelist() if n.endswith(".dist-info/METADATA")]
        if not names:
            raise ValueError(f"{wheel.name}: not a wheel (no METADATA)")
        text = archive.read(names[0]).decode("utf-8")
    fields: dict[str, str] = {}
    for line in text.split("\n\n", 1)[0].splitlines():
        key, _, value = line.partition(": ")
        fields.setdefault(key, value)
    return WheelInfo(fields["Name"], fields["Version"], fields.get("Requires-Python"))


class Archive:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    @property
    def simple(self) -> Path:
        return self.root / "simple"

    @property
    def apt(self) -> Path:
        return self.root / "apt"

    @property
    def artifacts(self) -> Path:
        return self.root / "artifacts" / "sha256"

    @property
    def results(self) -> Path:
        return self.root / "results"

    @property
    def mirror_url(self) -> str:
        """The URL prefix packages use to reach the mirror, for a local archive."""
        return self.artifacts.resolve().as_uri()

    def artifact(self, sha256: str) -> Path:
        return self.artifacts / sha256

    def has_artifact(self, sha256: str) -> bool:
        path = self.artifact(sha256)
        return path.is_file() and sha256_of(path) == sha256

    def add_artifact(self, source: Path, sha256: str) -> bool:
        """Copy a verified file into the mirror; False when it was already there (nothing added)."""
        if self.has_artifact(sha256):
            return False
        self.artifacts.mkdir(parents=True, exist_ok=True)
        part = self.artifact(sha256).with_name(f"{sha256}.part")
        shutil.copyfile(source, part)
        part.replace(self.artifact(sha256))
        return True

    def add_wheel(self, wheel: Path) -> Path:
        info = wheel_info(wheel)
        target = self.simple / normalize(info.name) / wheel.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(wheel, target)
        self.write_indexes()
        return target

    def add_deb(self, deb: Path) -> Path:
        """Copy a deb into ``apt/`` and rewrite the flat repository's index."""
        target = self.apt / deb.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(deb, target)
        self.write_apt_index()
        return target

    def write_apt_index(self) -> None:
        """``Packages``, ``Packages.gz`` and ``Release`` of the flat, unsigned repository in ``apt/``:
        ``deb [trusted=yes] file:/<archive>/apt ./``."""
        stanzas = []
        for deb in sorted(self.apt.glob("*.deb")):
            control = subprocess.run(
                ["dpkg-deb", "--field", str(deb)], capture_output=True, text=True, check=True
            ).stdout.rstrip("\n")
            stanzas.append(
                f"{control}\nFilename: ./{deb.name}\nSize: {deb.stat().st_size}\nSHA256: {sha256_of(deb)}\n"
            )
        packages = "\n".join(stanzas).encode("utf-8")
        compressed = gzip.compress(packages, mtime=0)
        (self.apt / "Packages").write_bytes(packages)
        (self.apt / "Packages.gz").write_bytes(compressed)
        listing = "".join(
            f" {hashlib.sha256(data).hexdigest()} {len(data)} {name}\n"
            for name, data in (("Packages", packages), ("Packages.gz", compressed))
        )
        date = datetime.datetime.now(datetime.UTC).strftime("%a, %d %b %Y %H:%M:%S UTC")
        (self.apt / "Release").write_text(
            f"Origin: ServeMI\nLabel: ServeMI archive\nArchitectures: amd64\nDate: {date}\n"
            f"SHA256:\n{listing}",
            encoding="utf-8",
        )

    def write_indexes(self) -> None:
        """Rewrite ``simple/index.html`` and every project page from the wheels on disk."""
        projects = sorted(p for p in self.simple.iterdir() if p.is_dir()) if self.simple.is_dir() else []
        links = "".join(f'    <a href="{p.name}/">{html.escape(p.name)}</a><br>\n' for p in projects)
        (self.simple / "index.html").write_text(_page("Simple index", links), encoding="utf-8")
        for project in projects:
            rows = []
            for wheel in sorted(project.glob("*.whl")):
                required = wheel_info(wheel).requires_python
                extra = f' data-requires-python="{html.escape(required)}"' if required else ""
                rows.append(
                    f'    <a href="{html.escape(wheel.name)}#sha256={sha256_of(wheel)}"{extra}>'
                    f"{html.escape(wheel.name)}</a><br>\n"
                )
            (project / "index.html").write_text(
                _page(f"Links for {project.name}", "".join(rows)), encoding="utf-8"
            )


def _page(title: str, body: str) -> str:
    return (
        '<!DOCTYPE html>\n<html>\n  <head>\n    <meta name="pypi:repository-version" content="1.0">\n'
        f"    <title>{html.escape(title)}</title>\n  </head>\n  <body>\n    <h1>{html.escape(title)}</h1>\n"
        f"{body}  </body>\n</html>\n"
    )
