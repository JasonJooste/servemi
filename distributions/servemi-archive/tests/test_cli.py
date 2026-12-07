"""The ``servemi-archive`` command."""

from __future__ import annotations

from servemi_archive.cli import main


def test_publish_and_serve_through_the_command(blob, make_run, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("SERVEMI__CACHE_DIR", str(tmp_path / "cache"))
    cache = tmp_path / "cache" / "artifacts" / "sha256"
    cache.mkdir(parents=True)
    (cache / blob[1]).write_bytes(blob[0])
    wheel = make_run()
    archive = tmp_path / "archive"
    assert main(["publish", str(wheel), "--archive", str(archive)]) == 0
    assert f"published {wheel.name} (1 artifact(s) mirrored, 0 already there)" in capsys.readouterr().out
    assert main(["serve", "--archive", str(archive)]) == 0
    assert "docker compose -f" in capsys.readouterr().out


def test_a_refusal_exits_2_with_one_line_per_message(make_run, tmp_path, capsys):
    code = main(["publish", str(make_run(result=False)), "--archive", str(tmp_path / "a")])
    assert code == 2
    assert capsys.readouterr().err.startswith("servemi-archive: not published:")


def test_no_command_and_the_version(capsys):
    assert main([]) == 2
    assert main(["--version"]) == 0
    assert capsys.readouterr().out.startswith("servemi-archive ")
