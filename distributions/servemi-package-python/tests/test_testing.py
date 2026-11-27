"""The wheel test's helpers (the real install runs in tests/e2e/test_package_test.py)."""

from __future__ import annotations

from pathlib import Path

from servemi_package_python.testing import _isolated, _last, _target_python


def test_the_target_python_is_the_locks_major_minor(tmp_path):
    lock = tmp_path / "pylock.toml"
    lock.write_text('[tool.servemi.inputs]\npython = "3.11.4"\n')
    assert _target_python(lock) == "3.11"


def test_the_package_commands_get_none_of_the_users_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("KNN__LOG__LEVEL", "debug")
    monkeypatch.setenv("PYTHONPATH", "/somewhere")
    monkeypatch.setenv("PATH", "/usr/bin")
    env = _isolated(tmp_path)
    assert "KNN__LOG__LEVEL" not in env and "PYTHONPATH" not in env
    assert env["HOME"] == str(tmp_path) and Path(env["XDG_CONFIG_HOME"]).parent == tmp_path
    assert env["PATH"] == "/usr/bin"


def test_the_last_line_of_output_is_the_reason():
    assert _last("a\n\nb\n") == "b" and _last("") == "no output"
