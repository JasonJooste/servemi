"""The command line: R-INT-001 (so far), R-INT-002, R-INT-005."""

import os
import pty
import subprocess
import sys

import pytest

from servemi.cli import main

SERVEMI = [sys.executable, "-m", "servemi"]


def run(args, **kwargs):
    env = {key: value for key, value in os.environ.items() if not key.startswith("SERVEMI__")}
    env.update(kwargs.pop("env", {}))
    return subprocess.run([*SERVEMI, *args], capture_output=True, text=True, env=env, **kwargs)


def test_help_lists_the_commands_and_no_field_flags(capsys):
    assert main(["--help"]) == 0
    out = capsys.readouterr().out
    assert "import" in out and "--metadata" not in out


def test_a_command_help_shows_its_options_and_the_config_but_no_document_fields(capsys):
    """R-INT-005: spec and package-config flags are hidden; ServeMI's config fields are shown, apart from
    the advanced env.reject_unknown (R-FUNC-CFG-008)."""
    assert main(["import", "--help"]) == 0
    out = capsys.readouterr().out
    assert "--config" in out and "--interactive" in out and "-i" in out
    for shown in (
        "--log.level {debug,info,warning,error}",
        "--specs-dir PATH",
        "--import.keep-failed-workspaces INTEGER",
    ):
        assert shown in out
    for hidden in ("--metadata", "--io.", "--env.reject-unknown"):
        assert hidden not in out
    # with no source named, every importer's config, each labelled (MVP-D-029)
    assert "--importer.entry STRING" in out and "--importer.output-form {dataframe," in out


def test_an_importers_help_lists_only_its_config(capsys):
    """Per-importer flags live on `servemi import <source>` (vision R-FUNC-IMP-001)."""
    assert main(["import", "python", "--help"]) == 0
    out = capsys.readouterr().out
    assert "Config of the python importer" in out and "--importer.entry STRING" in out
    assert "--importer.output-form" not in out
    assert main(["import", "mlflow", "--help"]) == 0
    out = capsys.readouterr().out
    assert "--importer.output-form" in out and "--importer.entry" not in out


def test_another_importers_setting_fails(tmp_path, capsys):
    assert main(["import", "python", ".", "--importer.output-form", "list"]) == 2
    assert (
        "importer.output_form is a setting of the mlflow importer, not of python" in capsys.readouterr().err
    )
    config = tmp_path / "c.yaml"
    config.write_text("importer: {entry: 'a:B'}\n")
    assert main(["import", "mlflow", "runs:/x/model", "--config", str(config)]) == 2
    assert "importer.entry is a setting of the python importer, not of mlflow" in capsys.readouterr().err
    result = run(["import", "python", "."], env={"SERVEMI__IMPORTER__OUTPUT_FORM": "list"})
    assert result.returncode == 2
    assert (
        "SERVEMI__IMPORTER__OUTPUT_FORM: importer.output_form is a setting of the mlflow importer"
        in result.stderr
    )


def test_an_unknown_command_fails_with_usage(capsys):
    assert main(["imprt"]) == 2
    assert "unknown command 'imprt'" in capsys.readouterr().err


def test_interactive_without_a_terminal_writes_nothing(tmp_path):
    result = run(["import", "python", str(tmp_path), "-i"], stdin=subprocess.DEVNULL, cwd=tmp_path)
    assert result.returncode == 2
    assert (
        result.stderr.strip()
        == "servemi import: --interactive needs a terminal; run without -i for an automatic import"
    )
    assert list(tmp_path.iterdir()) == []


def test_interactive_with_a_terminal_arrives_in_p3(tmp_path):
    primary, secondary = pty.openpty()
    try:
        result = run(["import", "python", str(tmp_path), "--interactive"], stdin=secondary, cwd=tmp_path)
    finally:
        os.close(primary)
        os.close(secondary)
    assert result.returncode == 2
    assert result.stderr.strip() == "servemi import: interactive import arrives in P3"
    assert list(tmp_path.iterdir()) == []


def test_interactive_fails_before_anything_else_is_read(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("a: [1\n")
    result = run(
        ["import", "python", ".", "-i", "--config", str(bad)],
        stdin=subprocess.DEVNULL,
        env={"SERVEMI__NOPE": "1"},
    )
    assert result.returncode == 2 and "needs a terminal" in result.stderr and "bad.yaml" not in result.stderr


def test_commands_run_with_stdin_closed(tmp_path):
    result = subprocess.run(
        [*SERVEMI, "--help"], stdin=subprocess.DEVNULL, capture_output=True, text=True, close_fds=True
    )
    assert result.returncode == 0
    closed = subprocess.run(
        [sys.executable, "-c", "import os, sys; os.close(0); from servemi.cli import main; sys.exit(main(['import', 'python', '.', '-i']))"],
        capture_output=True, text=True,
    )  # fmt: skip
    assert closed.returncode == 2 and "needs a terminal" in closed.stderr


def test_a_snake_case_field_flag_is_refused_naming_the_kebab_case_one(capsys):
    assert main(["import", "python", ".", "--io.parameters.top_k.default", "3"]) == 2
    assert (
        "unknown flag --io.parameters.top_k.default: use --io.parameters.top-k.default"
        in capsys.readouterr().err
    )


def test_an_unknown_field_flag_fails_naming_it(capsys):
    assert main(["import", "python", ".", "--metadata.vrsion", "1"]) == 2
    assert "unknown flag --metadata.vrsion (no field `metadata.vrsion`)" in capsys.readouterr().err


def test_a_field_flag_of_another_scope_names_the_scope(capsys):
    assert main(["import", "python", ".", "--device", "cpu"]) == 2
    assert "unknown flag --device (unknown field: it is a runtime setting" in capsys.readouterr().err


def test_a_field_flag_needs_a_value(capsys):
    assert main(["import", "python", ".", "--metadata.version"]) == 2
    assert "--metadata.version needs a value" in capsys.readouterr().err


@pytest.mark.parametrize("form", [["--metadata.version", "1.2.0"], ["--metadata.version=1.2.0"]])
def test_kebab_case_field_flags_are_accepted(form, capsys, monkeypatch):
    seen = {}

    def fake_run(options, levels):
        seen.update({a.path: a.value for a in levels.flags["spec"].assignments})
        return 0

    import servemi.commands.import_ as import_

    monkeypatch.setattr(import_, "run", fake_run)
    assert (
        main(["import", "python", ".", *form, "--io.parameters.top-k.default", "3", "--log.level", "debug"])
        == 0
    )
    assert seen == {("metadata", "version"): "1.2.0", ("io", "parameters", "top_k", "default"): 3}


def test_an_unknown_env_var_fails_the_command():
    result = run(["import", "python", "."], env={"SERVEMI__SPECS__DIR": "x"})
    assert result.returncode == 2
    assert "unknown environment variable SERVEMI__SPECS__DIR (no field `specs.dir`)" in result.stderr


def test_reject_unknown_false_warns_on_stderr():
    result = run(
        ["import", "python", "."], env={"SERVEMI__SPECS__DIR": "x", "SERVEMI__ENV__REJECT_UNKNOWN": "false"}
    )
    assert "WARNING: unknown environment variable SERVEMI__SPECS__DIR" in result.stderr
    assert result.stdout == ""


def test_importer_config_flags_go_to_the_importer(monkeypatch):
    seen = {}

    def fake_run(options, levels):
        seen.update({a.path: a.value for a in levels.flags["importer"].assignments})
        return 0

    import servemi.commands.import_ as import_

    monkeypatch.setattr(import_, "run", fake_run)
    assert (
        main(["import", "python", ".", "--importer.entry", "knn.model:Knn", "--importer.extract-io", "false"])
        == 0
    )
    assert seen == {("importer", "entry"): "knn.model:Knn", ("importer", "extract_io"): False}


def test_the_config_part_of_a_config_file_is_used(tmp_path, monkeypatch, capsys):
    """--config files are split: ServeMI's config go to the config (R-FUNC-CFG-002, MVP-D-029)."""
    seen = {}

    def fake_run(options, levels):
        seen["spec"] = [a.path for level in levels.files["spec"] for a in level.assignments]
        seen["importer"] = [a.path for level in levels.files["importer"] for a in level.assignments]
        return 0

    import servemi.commands.import_ as import_

    monkeypatch.setattr(import_, "run", fake_run)
    monkeypatch.setenv("SERVEMI__SPECS__DIR", "x")
    config = tmp_path / "c.yaml"
    config.write_text("env: {reject_unknown: false}\nmetadata: {name: knn}\nimporter: {entry: 'a:B'}\n")
    assert main(["import", "python", ".", "--config", str(config)]) == 0
    assert seen == {"spec": [("metadata", "name")], "importer": [("importer", "entry")]}
    assert "unknown environment variable SERVEMI__SPECS__DIR" in capsys.readouterr().err  # a warning now


def test_an_unknown_key_in_a_config_file_fails(tmp_path, capsys):
    config = tmp_path / "c.yaml"
    config.write_text("metadata: {nme: knn}\nlog: {lvl: debug}\n")
    assert main(["import", "python", ".", "--config", str(config)]) == 2
    err = capsys.readouterr().err
    assert "no field `metadata.nme`" in err and "no field `log.lvl`" in err


def test_an_unknown_importer_env_var_fails_every_command():
    result = run(["import", "python", "."], env={"SERVEMI__IMPORTER__ENTRI": "a:B"})
    assert result.returncode == 2
    assert (
        "unknown environment variable SERVEMI__IMPORTER__ENTRI (no field `importer.entri`)" in result.stderr
    )


FLAGS = {"--specs-dir", "--packages-dir", "--archive-dir", "--cache-dir"}
READS = {
    "import": ["import", "python"],
    "package": ["package", "python"],
    "package test": ["package", "test"],
    "import-and-package": ["import-and-package", "python", "python"],
    "spec validate": ["spec", "validate"],
}
LISTED = {
    "import": {"--specs-dir", "--packages-dir", "--cache-dir", "--import.keep-failed-workspaces"},
    "package": {"--packages-dir", "--archive-dir", "--cache-dir", "--packaging.keep-failed-runs"},
    "package test": {"--cache-dir"},
    "import-and-package": FLAGS | {"--import.keep-failed-workspaces", "--packaging.keep-failed-runs"},
    "spec validate": set(),
}


@pytest.mark.parametrize("command", READS)
def test_a_commands_help_lists_only_the_config_it_reads(command, capsys):
    """MVP-D-063: each config field records the commands that read it, and --help lists those."""
    assert main([*READS[command], "--help"]) == 0
    out = capsys.readouterr().out
    listed = {line.split()[0] for line in out.splitlines() if line.startswith("  --")}
    from servemi.config import READ_BY

    every = {f"--{path.replace('_', '-')}" for path in READ_BY}
    assert listed & every == LISTED[command] | {"--log.level", "--log.format"}


def test_every_config_field_names_the_commands_that_read_it():
    from servemi.config import COMMANDS, READ_BY, ServemiConfig, setting_rows

    assert set(READ_BY) == {row[0] for row in setting_rows(ServemiConfig)}
    assert all(commands and commands <= set(COMMANDS) for commands in READ_BY.values())


def test_a_setting_a_command_does_not_read_is_still_accepted(tmp_path, capsys):
    main(["spec", "validate", str(tmp_path / "spec.yaml"), "--archive-dir", str(tmp_path)])
    assert "unrecognized" not in capsys.readouterr().err
