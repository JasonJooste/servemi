"""``servemi-archive publish`` (R-FUNC-REPO-005, R-FUNC-REPO-006) and the layout it writes (MVP-V-016)."""

from __future__ import annotations

import gzip
import hashlib
import re

import pytest

from servemi.errors import ServemiError
from servemi_archive import publish
from servemi_archive.layout import Archive, normalize
from servemi_archive.serve import write_server_files


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_a_tested_wheel_is_published_with_its_mirror_and_indexes(blob, make_run, fetcher, tmp_path):
    wheel = make_run()
    archive = tmp_path / "archive"
    (done,) = publish([wheel], archive, fetch=fetcher.__call__)
    assert (done.artifacts_added, done.artifacts_present) == (1, 0)
    assert (archive / "artifacts" / "sha256" / blob[1]).read_bytes() == blob[0]
    project = archive / "simple" / "knn-model"
    assert (project / wheel.name).read_bytes() == wheel.read_bytes()
    page = (project / "index.html").read_text()
    assert f'href="{wheel.name}#sha256={sha(wheel)}"' in page and 'data-requires-python="&gt;=3.11"' in page
    assert 'href="knn-model/"' in (archive / "simple" / "index.html").read_text()
    assert (archive / "results" / f"{wheel.name}.test-result.yaml").is_file()


def test_a_second_package_sharing_an_artifact_adds_nothing(make_run, fetcher, tmp_path):
    archive = tmp_path / "archive"
    publish([make_run(name="one")], archive, fetch=fetcher)
    before = len(fetcher.calls)
    (done,) = publish([make_run(name="two")], archive, fetch=fetcher)
    assert (done.artifacts_added, done.artifacts_present) == (0, 1)
    assert len(fetcher.calls) == before  # not even downloaded again
    assert len(list((archive / "artifacts" / "sha256").iterdir())) == 1
    assert sorted(p.name for p in (archive / "simple").iterdir() if p.is_dir()) == ["one", "two"]


def test_the_cache_is_used_before_the_network(blob, make_run, fetcher, tmp_path):
    cache = tmp_path / "cache" / "artifacts" / "sha256"
    cache.mkdir(parents=True)
    (cache / blob[1]).write_bytes(blob[0])
    publish([make_run()], tmp_path / "archive", cache=tmp_path / "cache", fetch=fetcher)
    assert fetcher.calls == []


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"result": False}, "has no passing test result"),
        ({"status": "failed"}, "its status is failed"),
        ({"status": "not-tested"}, "its status is not-tested"),
    ],
)
def test_a_wheel_without_a_passing_result_is_refused_and_nothing_is_written(
    make_run, fetcher, tmp_path, kwargs, message
):
    archive = tmp_path / "archive"
    with pytest.raises(ServemiError, match=message):
        publish([make_run(**kwargs)], archive, fetch=fetcher)
    assert not archive.exists() and fetcher.calls == []


def test_a_wheel_that_changed_after_its_test_is_refused(make_run, fetcher, tmp_path):
    wheel = make_run()
    wheel.write_bytes(wheel.read_bytes() + b"x")
    with pytest.raises(ServemiError, match="changed after it was tested"):
        publish([wheel], tmp_path / "archive", fetch=fetcher)


def test_an_edited_package_config_is_refused(make_run, fetcher, tmp_path):
    wheel = make_run()
    config = wheel.parent.parent / "package-config.yaml"
    config.write_text(config.read_text().replace("knn_model", "other", 1))
    with pytest.raises(ServemiError, match="changed since it was written"):
        publish([wheel], tmp_path / "archive", fetch=fetcher)


@pytest.mark.parametrize(
    "source", ["file:///home/ada/w.bin", "/home/ada/w.bin", "http://localhost:5000/w.bin"]
)
def test_a_package_with_a_development_source_is_refused(make_run, fetcher, tmp_path, source):
    with pytest.raises(ServemiError, match="development sources"):
        publish([make_run(sources=[source])], tmp_path / "archive", fetch=fetcher)


def test_the_local_mirror_url_of_a_target_archive_is_not_a_development_source(
    blob, make_run, fetcher, tmp_path
):
    wheel = make_run(
        sources=["https://example.org/w.bin", f"file:///home/ada/archive/artifacts/sha256/{blob[1]}"]
    )
    publish([wheel], tmp_path / "archive", fetch=fetcher)


def test_an_artifact_that_cannot_be_got_or_does_not_match_fails_before_anything_is_written(
    make_run, tmp_path
):
    archive = tmp_path / "archive"

    def wrong(url, target):
        target.write_bytes(b"other")

    with pytest.raises(ServemiError, match="checksum differs") as caught:
        publish([make_run()], archive, fetch=wrong)
    assert caught.value.exit_code == 4  # the environment, not a bad package

    def down(url, target):
        raise OSError("unreachable")

    with pytest.raises(ServemiError, match="can't be mirrored"):
        publish([make_run()], archive, fetch=down)
    assert not archive.exists()


def test_one_bad_wheel_in_a_list_publishes_none(make_run, fetcher, tmp_path):
    archive = tmp_path / "archive"
    with pytest.raises(ServemiError):
        publish([make_run(name="good"), make_run(name="bad", status="failed")], archive, fetch=fetcher)
    assert not archive.exists()


def test_a_wheel_with_only_bundled_artifacts_mirrors_nothing(make_run, fetcher, tmp_path):
    (done,) = publish([make_run(bundled=True)], tmp_path / "archive", fetch=fetcher)
    assert done.artifacts_added == 0 and fetcher.calls == []


def test_a_file_outside_a_run_and_another_kind_are_refused(make_run, fetcher, tmp_path):
    stray = tmp_path / "x.whl"
    stray.write_bytes(b"x")
    with pytest.raises(ServemiError, match="not in the dist/"):
        publish([stray], tmp_path / "archive", fetch=fetcher)
    odd = make_run().parent / "knn_1.0.0.tar.gz"
    odd.write_bytes(b"x")
    with pytest.raises(ServemiError, match="only wheels and debs"):
        publish([odd], tmp_path / "archive", fetch=fetcher)


def test_names_are_normalised_for_the_index():
    assert normalize("Knn_Model.v2") == "knn-model-v2"


def test_the_layout_finds_a_verified_artifact_only(blob, tmp_path):
    archive = Archive(tmp_path)
    source = tmp_path / "f"
    source.write_bytes(blob[0])
    assert archive.add_artifact(source, blob[1]) is True and archive.add_artifact(source, blob[1]) is False
    archive.artifact(blob[1]).write_bytes(b"corrupt")
    assert not archive.has_artifact(blob[1])  # a corrupt file is replaced by the next publish
    assert archive.add_artifact(source, blob[1]) is True


def test_serve_writes_a_read_only_compose_file(tmp_path):
    compose, command = write_server_files(tmp_path, 9090)
    text = compose.read_text()
    assert '"9090:80"' in text and f"{tmp_path.resolve()}:/usr/share/nginx/html:ro" in text
    assert command == f"docker compose -f {compose} up -d"
    assert re.search(r"location ~ /\\\.", (compose.parent / "nginx.conf").read_text())


def test_a_tested_deb_is_published_into_a_flat_apt_repository(make_deb, blob, fetcher, tmp_path):
    deb = make_deb()
    archive = tmp_path / "archive"
    (done,) = publish([deb], archive, fetch=fetcher)
    assert (done.artifacts_added, done.artifacts_present) == (1, 0)  # the artifacts of the run's wheel
    assert (archive / "artifacts" / "sha256" / blob[1]).is_file()
    assert (archive / "apt" / deb.name).read_bytes() == deb.read_bytes()
    packages = (archive / "apt" / "Packages").read_text()
    assert "Package: knn-model\nVersion: 1.0.0\nArchitecture: amd64\n" in packages
    assert f"Filename: ./{deb.name}\n" in packages and f"SHA256: {sha(deb)}\n" in packages
    assert gzip.decompress((archive / "apt" / "Packages.gz").read_bytes()).decode() == packages
    release = (archive / "apt" / "Release").read_text()
    assert "Packages.gz" in release and sha(archive / "apt" / "Packages") in release
    assert (archive / "results" / f"{deb.name}.test-result.yaml").is_file()
    assert not (archive / "simple").exists()  # a deb adds nothing to the wheel index


def test_every_published_deb_is_in_the_index(make_deb, fetcher, tmp_path):
    archive = tmp_path / "archive"
    publish([make_deb()], archive, fetch=fetcher)
    publish([make_deb()], archive, fetch=fetcher)
    assert (archive / "apt" / "Packages").read_text().count("Package: knn-model") == 1  # the same file


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"result": False}, "has no passing test result"),
        ({"status": "not-tested"}, "its status is not-tested"),
        ({"keep_wheel": False}, "needs the one wheel of its run"),
        ({"sources": ["file:///x/dev.bin"]}, "development sources"),
    ],
)
def test_a_deb_is_refused_like_a_wheel(make_deb, fetcher, tmp_path, kwargs, message):
    deb = make_deb(**kwargs)
    with pytest.raises(ServemiError, match=message):
        publish([deb], tmp_path / "archive", fetch=fetcher)
    assert not (tmp_path / "archive").exists()


def test_a_deb_changed_after_its_test_is_refused(make_deb, fetcher, tmp_path):
    deb = make_deb()
    deb.write_bytes(deb.read_bytes() + b"x")
    with pytest.raises(ServemiError, match="changed after it was tested"):
        publish([deb], tmp_path / "archive", fetch=fetcher)
