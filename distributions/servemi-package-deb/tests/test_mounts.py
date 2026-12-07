"""The container test mounts the directories of the local wheels a lock names (MVP-D-050, MVP-D-053)."""

from __future__ import annotations

from servemi_package_deb.testing import find_links_mounts


def test_the_local_wheels_a_lock_names_are_mounted_at_their_paths(tmp_path):
    wheels = tmp_path / "cache" / "local-wheels" / "abc"
    wheels.mkdir(parents=True)
    other = tmp_path / "links"
    other.mkdir()
    lock = tmp_path / "pylock.toml"
    lock.write_text(
        f'[[packages]]\nwheels = [{{ url = "file://{wheels}/servemi_spec-0.1.0-py3-none-any.whl" }}]\n'
        f'[[packages]]\nwheels = [{{ url = "file://{wheels}/servemi_inference_runtime-0.1.0-py3-none-any.whl" }}]\n'
        '[[packages]]\nwheels = [{ url = "https://files.example.org/numpy-2.0-py3-none-any.whl" }]\n',
        encoding="utf-8",
    )
    mounts = find_links_mounts({"UV_FIND_LINKS": str(other)}, [lock])
    assert mounts == ["-v", f"{other}:{other}:ro", "-v", f"{wheels}:{wheels}:ro"]


def test_nothing_is_mounted_without_local_wheels(tmp_path):
    assert find_links_mounts({}, []) == []
