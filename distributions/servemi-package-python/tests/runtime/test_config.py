"""A generated package's config: levels, names, scopes, the Python API (R-FUNC-CFG-002, -003, -008, R-INT-010, -011, -022, R-OBS-001)."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from servemi_inference_runtime.wire import EnvironmentFailure

PREDICT = '{"inputs": {"text": "t"}}'


def predict(built, *args, env=None):
    return built.cli(*args, "predict", stdin=PREDICT, env=env)


def args_of(run):
    assert run.returncode == 0, run.stderr.decode() + run.stdout.decode()
    return json.loads(json.loads(run.stdout)["outputs"]["answer"])


def test_defaults(configured):
    assert args_of(predict(configured)) == {"device": "cpu", "leaf_size": 30, "mode": "fast"}


def test_each_level_overrides_the_one_below(configured, tmp_path):
    home = configured.home
    system_like = home / "config" / "servemi-model-rt-conf"
    system_like.mkdir(parents=True)
    (system_like / "config.yaml").write_text("inference_args:\n  leaf_size: 40\n  mode: slow\n")
    assert args_of(predict(configured)) == {"device": "cpu", "leaf_size": 40, "mode": "slow"}
    env = {"RT_CONF__INFERENCE_ARGS__LEAF_SIZE": "50"}
    assert args_of(predict(configured, env=env))["leaf_size"] == 50
    given = tmp_path / "given.yaml"
    given.write_text("inference_args:\n  leaf_size: 60\n")
    run = predict(configured, "--config", str(given), env=env)
    assert args_of(run) == {"device": "cpu", "leaf_size": 60, "mode": "slow"}
    run = predict(configured, "--config", str(given), "--inference-args.leaf-size", "70", env=env)
    assert args_of(run)["leaf_size"] == 70
    run = predict(configured, "--inference-args.leaf-size=71")
    assert args_of(run)["leaf_size"] == 71


def test_a_later_config_file_wins(configured, tmp_path):
    one, two = tmp_path / "1.yaml", tmp_path / "2.yaml"
    one.write_text("inference_args:\n  mode: a\n")
    two.write_text("inference_args:\n  mode: b\n")
    assert args_of(predict(configured, "--config", str(one), "--config", str(two)))["mode"] == "b"


def test_unknown_environment_variables_fail_naming_them(configured):
    run = predict(configured, env={"RT_CONF__LEAF_SIZE": "5"})
    assert run.returncode == 4
    assert "unknown environment variable RT_CONF__LEAF_SIZE (no field `leaf_size`" in run.stderr.decode()


def test_reject_unknown_false_turns_it_into_a_warning(configured):
    env = {"RT_CONF__LEAF_SIZE": "5", "RT_CONF__ENV__REJECT_UNKNOWN": "false"}
    run = predict(configured, env=env)
    assert run.returncode == 0
    assert "unknown environment variable RT_CONF__LEAF_SIZE" in run.stderr.decode()


def test_a_field_of_another_scope_names_the_scope(configured):
    run = predict(configured, env={"RT_CONF__INSTALL_ROOT": "/opt/x"})
    assert run.returncode == 4
    assert "package config" in run.stderr.decode()
    run = predict(configured, "--log.level", "debug", "--metadata.name", "x")
    assert run.returncode == 2  # an unknown option, not a setting


def test_the_device_is_a_setting_of_its_own(configured, tmp_path):
    run = predict(configured, env={"RT_CONF__INFERENCE_ARGS__DEVICE": "cpu"})
    assert run.returncode == 4
    assert "no field `inference_args.device`; set `device`" in run.stderr.decode()
    run = predict(configured, "--device", "cuda")
    assert run.returncode == 4 and "device class 'cuda' arrives in P3" in run.stderr.decode()
    run = predict(configured, "--device", "tpu")
    assert run.returncode == 4 and "unknown device class 'tpu' (expected cpu)" in run.stderr.decode()
    assert args_of(predict(configured, "--device", "cpu"))["device"] == "cpu"


def test_a_snake_case_flag_segment_is_refused_with_the_kebab_case_spelling(configured):
    run = predict(configured, "--inference-args.leaf_size", "3")
    assert run.returncode == 2  # a usage error: the package's flags are declared (MVP-D-055)
    assert "use --inference-args.leaf-size" in run.stderr.decode()


def test_an_invalid_value_names_the_field(configured):
    run = predict(configured, "--inference-args.leaf-size", "0")
    assert run.returncode == 4
    assert "inference_args.leaf_size" in run.stderr.decode()
    run = predict(configured, "--codec", "msgpack")
    assert run.returncode == 4 and "codec" in run.stderr.decode()


def test_logging_goes_to_stderr_in_the_chosen_format(configured):
    run = predict(
        configured,
        "--log.level",
        "debug",
        "--log.format",
        "json",
        "--env.reject-unknown",
        "false",
        env={"RT_CONF__NOPE": "1"},
    )
    assert run.returncode == 0
    lines = [json.loads(line) for line in run.stderr.decode().splitlines() if line.startswith("{")]
    assert lines and lines[0]["level"] == "warning"
    assert json.loads(run.stdout)  # stdout stays one document


def test_the_constructor_reads_no_config_and_from_env_does(configured):
    module = configured.load()
    import os

    os.environ["RT_CONF__INFERENCE_ARGS__LEAF_SIZE"] = "not a number"
    try:
        model = module.Model()  # the plain constructor ignores the environment
        assert model.config.inference_args.leaf_size == 30
        with pytest.raises(EnvironmentFailure) as caught:
            module.Model.from_env()
        assert "leaf_size" in str(caught.value)
        os.environ["RT_CONF__INFERENCE_ARGS__LEAF_SIZE"] = "7"
        assert module.Model.from_env().config.inference_args.leaf_size == 7
        os.environ["RT_CONF__NOPE"] = "1"
        with pytest.raises(EnvironmentFailure) as caught:
            module.Model.from_env()
        assert "RT_CONF__NOPE" in str(caught.value)
    finally:
        for key in ("RT_CONF__INFERENCE_ARGS__LEAF_SIZE", "RT_CONF__NOPE"):
            os.environ.pop(key, None)


def test_fields_given_to_the_constructor_are_validated(configured):
    module = configured.load()
    model = module.Model(inference_args={"leaf_size": 9})
    assert model.config.inference_args.leaf_size == 9
    with pytest.raises(EnvironmentFailure):
        module.Model(inference_args={"leaf_size": 0})
    with pytest.raises(EnvironmentFailure):
        module.Model(device="cuda")
    with pytest.raises(TypeError):
        module.Model(module.Config(), device="cpu")


def test_the_api_takes_the_generated_classes_only(configured):
    module = configured.load()
    model = module.Model()
    with pytest.raises(TypeError, match="predict takes Inputs, not dict; use Inputs\\(\\*\\*d\\)"):
        model.predict({"text": "t"})
    with pytest.raises(TypeError, match="predict_batch takes InputsBatch"):
        model.predict_batch(module.Inputs(text="t"))
    outputs = model.predict(module.Inputs(text="t"))
    assert json.loads(outputs.answer)["leaf_size"] == 30
    batch = model.predict_batch(module.InputsBatch(text=["a", "b"]))
    assert len(batch.answer) == 2


def test_assignments_to_the_config_are_validated_and_it_has_from_env(configured):
    module = configured.load()
    config = module.Model().config
    config.inference_args.leaf_size = 12
    assert config.inference_args.leaf_size == 12
    with pytest.raises(ValidationError):
        config.codec = "msgpack"
    assert module.Config.from_env().inference_args.leaf_size == 30
    assert module.Model(module.Config.from_env(device="cpu")).config.device == "cpu"
