"""``servemi-archive publish``: what may enter the archive, and how (MVP-V-016, R-FUNC-REPO-005, -006)."""

from __future__ import annotations

import json
import re
import shutil
import tempfile
import urllib.request
import zipfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from servemi.errors import EXIT_ENVIRONMENT, EXIT_INVALID, ServemiError
from servemi.packaging.testing import RESULT_FILE, check_run_config, locate_run
from servemi_archive.layout import Archive, sha256_of
from servemi_spec import is_development_source
from servemi_spec._runtime.yamlconf import dump_yaml, load_yaml_file, to_plain

__all__ = ["Published", "download", "publish"]

_MIRROR_SHAPE = re.compile(r"/artifacts/sha256/[0-9a-f]{64}$")


def download(url: str, target: Path) -> None:
    """Fetch an ``https://`` or ``file://`` URL into ``target``."""
    scheme = urlparse(url).scheme
    if scheme not in ("https", "file"):
        raise OSError(f"{scheme or 'a path'} sources can't be downloaded")
    with urllib.request.urlopen(url, timeout=60) as response, target.open("wb") as out:  # noqa: S310
        shutil.copyfileobj(response, out)


@dataclass
class Published:
    distributable: str
    artifacts_added: int = 0
    artifacts_present: int = 0
    notes: list[str] = field(default_factory=list)


def _manifest(wheel: Path) -> Mapping[str, Any]:
    with zipfile.ZipFile(wheel) as archive:
        names = [n for n in archive.namelist() if n.endswith("/_manifest.json")]
        if not names:
            raise ServemiError(
                f"not published: {wheel.name} has no artifact manifest", exit_code=EXIT_INVALID
            )
        return json.loads(archive.read(names[0]))["artifacts"]


def _files(manifest: Mapping[str, Any]) -> Iterable[tuple[str, Mapping[str, Any]]]:
    """(label, entry) of every downloaded file; bundled ones are in the wheel."""
    for name, entry in manifest.items():
        if entry["kind"] == "file":
            yield name, entry
        elif entry["kind"] == "group":
            for relative, item in entry["files"].items():
                yield f"{name}/{relative}", item


def _upstream(sources: Sequence[str]) -> list[str]:
    return [s for s in sources if not _MIRROR_SHAPE.search(s)]


def check_result(distributable: Path, run: Path) -> None:
    """Only a distributable whose hash has a passing test result is published (vision D-036)."""
    name = distributable.name
    path = run / RESULT_FILE
    if not path.is_file():
        raise ServemiError(
            f"not published: {name} has no passing test result "
            f"({RESULT_FILE} is missing, run `servemi package test`)",
            exit_code=EXIT_INVALID,
        )
    entries = [
        r for r in (to_plain(load_yaml_file(path)).get("results") or []) if r.get("distributable") == name
    ]
    if not entries:
        raise ServemiError(f"not published: {name} has no passing test result", exit_code=EXIT_INVALID)
    entry = entries[-1]
    if entry.get("status") != "passed":
        reason = f": {entry['reason']}" if entry.get("reason") else ""
        raise ServemiError(
            f"not published: {name} has no passing test result (its status is {entry.get('status')}{reason})",
            exit_code=EXIT_INVALID,
        )
    found = sha256_of(distributable)
    if entry.get("sha256") != found:
        raise ServemiError(
            f"not published: {name} changed after it was tested "
            f"(sha256 is {found}, the test was of {entry.get('sha256')})",
            exit_code=EXIT_INVALID,
        )


def _plan(
    wheel: Path, archive: Archive, cache: Path | None, fetch: Callable[[str, Path], None], scratch: Path
):
    """Check every artifact and get what the mirror lacks into ``scratch``; changes nothing in the archive."""
    manifest = _manifest(wheel)
    development = [
        f"{label} ({source})"
        for label, entry in _files(manifest)
        for source in _upstream(entry["sources"])
        if is_development_source(source)
    ]
    if development:
        raise ServemiError(
            [
                f"not published: {wheel.name} has artifacts with development sources:",
                *(f"  {d}" for d in development),
            ],
            exit_code=EXIT_INVALID,
        )
    wanted: dict[str, Path] = {}
    present = 0
    for label, entry in _files(manifest):
        digest = entry["sha256"]
        if archive.has_artifact(digest):
            present += 1
            continue
        if digest in wanted:
            continue
        target = scratch / digest
        cached = cache / "artifacts" / "sha256" / digest if cache is not None else None
        if cached is not None and cached.is_file() and sha256_of(cached) == digest:
            shutil.copyfile(cached, target)
        else:
            tried = []
            for source in _upstream(entry["sources"]):
                try:
                    fetch(source, target)
                except (OSError, ValueError) as error:
                    tried.append(f"{source}: {error}")
                    continue
                if sha256_of(target) == digest:
                    break
                tried.append(f"{source}: the checksum differs from {digest}")
            else:
                raise ServemiError(
                    [
                        f"not published: artifact {label} of {wheel.name} can't be mirrored:",
                        *(f"  {t}" for t in tried or ["no upstream source"]),
                    ],
                    exit_code=EXIT_ENVIRONMENT,
                )
        wanted[digest] = target
    return wanted, present


def _wheel_of(distributable: Path) -> Path:
    """The wheel whose artifact manifest applies: itself, or the one built beside a deb (the deb's
    postinst fetches the same artifacts, MVP-D-036)."""
    if distributable.suffix == ".whl":
        return distributable
    wheels = sorted(distributable.parent.glob("*.whl"))
    if len(wheels) != 1:
        raise ServemiError(
            f"not published: {distributable.name}: needs the one wheel of its run beside it "
            f"(it lists the artifacts to mirror), found {len(wheels)}",
            exit_code=EXIT_INVALID,
        )
    return wheels[0]


def publish(
    distributables: Sequence[Path],
    archive_root: Path,
    *,
    cache: Path | None = None,
    fetch: Callable[[str, Path], None] = download,
) -> list[Published]:
    """Publish tested wheels and debs: all checks and downloads first, then the writes."""
    archive = Archive(archive_root)
    work: list[tuple[Path, Path, dict[str, Path], int]] = []
    with tempfile.TemporaryDirectory(prefix="servemi-archive-") as scratch_name:
        scratch = Path(scratch_name)
        for number, distributable in enumerate(distributables):
            run = locate_run(distributable)
            if distributable.suffix not in (".whl", ".deb"):
                raise ServemiError(
                    f"not published: {distributable.name}: only wheels and debs can be published",
                    exit_code=EXIT_INVALID,
                )
            check_run_config(run)
            check_result(distributable, run)
            folder = scratch / str(number)
            folder.mkdir()
            wanted, present = _plan(_wheel_of(distributable), archive, cache, fetch, folder)
            work.append((distributable, run, wanted, present))
        published = []
        for distributable, run, wanted, present in work:
            added = 0
            for digest, path in wanted.items():
                added += archive.add_artifact(path, digest)
            if distributable.suffix == ".deb":
                archive.add_deb(distributable)
            else:
                archive.add_wheel(distributable)
            archive.results.mkdir(parents=True, exist_ok=True)
            entries = [
                r
                for r in to_plain(load_yaml_file(run / RESULT_FILE))["results"]
                if r["distributable"] == distributable.name
            ]
            (archive.results / f"{distributable.name}.test-result.yaml").write_text(
                dump_yaml({"results": entries}), encoding="utf-8"
            )
            published.append(Published(distributable.name, added, present + len(wanted) - added))
    return published
