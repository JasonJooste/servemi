"""ServeMI's settings: R-FUNC-CFG-001, R-FUNC-CFG-002, R-FUNC-CFG-008, R-INT-004 (a ServeMI setting)."""

from pathlib import Path

import pytest

from servemi.config.documents import load_config_files, settings_document, spec_document
from servemi.config.startup import load_settings
from servemi.errors import ServemiError
from servemi.settings import ServemiSettings, settings_reference


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def test_defaults(clean_env):
    settings = load_settings({"HOME": str(clean_env)}).settings
    assert settings.log.level == "info" and settings.log.format == "text"
    assert settings.specs_dir == Path("specs") and settings.packages_dir == Path("packages")
    assert settings.archive_dir == clean_env / ".local/share/servemi/archive"
    assert settings.cache_dir == clean_env / ".cache/servemi"
    assert settings.import_.keep_failed_workspaces == 5 and settings.packaging.keep_failed_runs == 5
    assert settings.env.reject_unknown is True


def test_xdg_variables_are_honoured(clean_env, monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    write(tmp_path / "config" / "servemi" / "config.yaml", "log: {level: debug}\n")
    import os

    settings = load_settings(dict(os.environ)).settings
    assert settings.archive_dir == tmp_path / "data/servemi/archive"
    assert settings.cache_dir == tmp_path / "cache/servemi"
    assert settings.log.level == "debug"


def test_a_relative_xdg_variable_is_ignored(clean_env, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", "relative/cache")
    assert ServemiSettings().cache_dir == clean_env / ".cache/servemi"


def test_precedence_defaults_file_env_config_flags(clean_env, tmp_path):
    """Each level overrides the one below (R-FUNC-CFG-002)."""
    write(
        clean_env / ".config/servemi/config.yaml",
        "specs_dir: /from/user/config\nlog: {level: debug, format: json}\n",
    )
    environ = {"HOME": str(clean_env), "SERVEMI__SPECS_DIR": "/from/env", "SERVEMI__LOG__LEVEL": "warning"}
    config = write(tmp_path / "c.yaml", "specs_dir: /from/config\n")
    levels = load_config_files([config], {"servemi": settings_document(), "spec": spec_document()})["servemi"]

    assert load_settings(environ).settings.specs_dir == Path("/from/env")
    assert load_settings(environ, extra_levels=levels).settings.specs_dir == Path("/from/config")
    flagged = load_settings(environ, extra_levels=levels, flags=[("--specs-dir", "/from/flag")]).settings
    assert flagged.specs_dir == Path("/from/flag")
    # leaves merge: log.format comes from the user file, log.level from the environment
    assert (flagged.log.level, flagged.log.format) == ("warning", "json")
    assert load_settings({"HOME": str(clean_env)}).settings.log.level == "debug"


def test_nested_env_names(clean_env):
    environ = {
        "HOME": str(clean_env),
        "SERVEMI__IMPORT__KEEP_FAILED_WORKSPACES": "2",
        "SERVEMI__ENV__REJECT_UNKNOWN": "true",
    }
    assert load_settings(environ).settings.import_.keep_failed_workspaces == 2


def test_an_unknown_env_var_fails_naming_it(clean_env):
    with pytest.raises(ServemiError) as caught:
        load_settings({"HOME": str(clean_env), "SERVEMI__SPECS__DIR": "x"})
    assert caught.value.messages == [
        "unknown environment variable SERVEMI__SPECS__DIR (no field `specs.dir`)"
    ]


def test_unknown_spec_and_package_env_vars_fail_every_command(clean_env):
    with pytest.raises(ServemiError) as caught:
        load_settings(
            {
                "HOME": str(clean_env),
                "SERVEMI__SPEC__METADATA__VRSION": "1",
                "SERVEMI__PACKAGE__DEB__RELEAS": "noble",
            }
        )
    assert caught.value.messages == [
        "unknown environment variable SERVEMI__SPEC__METADATA__VRSION (no field `metadata.vrsion`)",
        "unknown environment variable SERVEMI__PACKAGE__DEB__RELEAS (no field `deb.releas`)",
    ]


def test_known_document_env_vars_pass(clean_env):
    load_settings(
        {
            "HOME": str(clean_env),
            "SERVEMI__SPEC__METADATA__VERSION": "1.2.0",
            "SERVEMI__PACKAGE__DEB__RELEASE": "noble",
        }
    )


@pytest.mark.parametrize("where", ["env", "user file"])
def test_reject_unknown_false_turns_the_error_into_a_warning(clean_env, where):
    environ = {"HOME": str(clean_env), "SERVEMI__SPECS__DIR": "x", "SERVEMI__SPEC__NOPE": "1"}
    if where == "env":
        environ["SERVEMI__ENV__REJECT_UNKNOWN"] = "false"
    else:
        write(clean_env / ".config/servemi/config.yaml", "env: {reject_unknown: false}\n")
    startup = load_settings(environ)
    assert startup.warnings == [
        "unknown environment variable SERVEMI__SPECS__DIR (no field `specs.dir`)",
        "unknown environment variable SERVEMI__SPEC__NOPE (no field `nope`)",
    ]


def test_an_unknown_key_in_the_user_file_or_a_flag_always_fails(clean_env):
    write(clean_env / ".config/servemi/config.yaml", "env: {reject_unknown: false}\nlogs: {level: debug}\n")
    with pytest.raises(ServemiError, match="config.yaml: no field `logs.level`"):
        load_settings({"HOME": str(clean_env)})
    (clean_env / ".config/servemi/config.yaml").unlink()
    with pytest.raises(ServemiError, match="unknown flag --log.lvl"):
        load_settings({"HOME": str(clean_env)}, flags=[("--log.lvl", "debug")])


@pytest.mark.parametrize(
    ("environ", "line"),
    [
        ({"SERVEMI__IMPORT__KEEP_FAILED_WORKSPACES": "many"}, "import.keep_failed_workspaces: wrong type: got a string (expected an integer)"),
        ({"SERVEMI__IMPORT__KEEP_FAILED_WORKSPACES": "-1"}, "import.keep_failed_workspaces: -1 is out of range (expected at least 0)"),
        ({"SERVEMI__LOG__LEVEL": "loud"}, "log.level: invalid value 'loud' (expected 'debug', 'info', 'warning' or 'error')"),
    ],
)  # fmt: skip
def test_setting_errors_name_the_path_and_what_was_expected(clean_env, environ, line):
    with pytest.raises(ServemiError) as caught:
        load_settings({"HOME": str(clean_env), **environ})
    assert caught.value.messages == [line]


def test_the_settings_reference_lists_every_setting():
    page = settings_reference()
    assert page.startswith("## ServeMI settings\n")
    for row in [
        "| `log.level` |",
        "| `specs_dir` | path | `./specs` | `SERVEMI__SPECS_DIR` |",
        "| `archive_dir` | path | `$XDG_DATA_HOME/servemi/archive` |",
        "| `import.keep_failed_workspaces` | integer | `5` | `SERVEMI__IMPORT__KEEP_FAILED_WORKSPACES` |",
        "| `env.reject_unknown` | boolean | `true` | `SERVEMI__ENV__REJECT_UNKNOWN` |",
        "## Importer settings: `python`",
        "| `importer.entry` | string | `null` | `SERVEMI__IMPORTER__ENTRY` |",
        "| `importer.output_form` |",
    ]:
        assert row in page
    assert sum(line.startswith("| `") for line in page.splitlines()) == 9 + 3 + 1


def test_environment_dependent_defaults_use_the_environment_given(clean_env, tmp_path):
    settings = load_settings(
        {"HOME": str(tmp_path / "elsewhere"), "XDG_CACHE_HOME": str(tmp_path / "c")}
    ).settings
    assert settings.archive_dir == tmp_path / "elsewhere/.local/share/servemi/archive"
    assert settings.cache_dir == tmp_path / "c/servemi"
