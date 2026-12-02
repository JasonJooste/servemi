"""The REST app over a stand-in session (MVP-V-015): routes, errors, OpenAPI, config."""

from __future__ import annotations

import importlib.util
import itertools
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from servemi_spec.names import distribution_name

COUNTER = itertools.count()
FAKE = Path(__file__).with_name("fake_session.py")
REQUEST = {"inputs": {"x": 1}, "parameters": {}}
BATCH = {"inputs": {"x": [1, 2]}, "parameters": {}}


def load_app(out: Path, rest: str, name: str):
    """The generated app package of ``out/rest`` as an importable package of its own."""
    directory = out / "rest" / "opt" / rest / "app"
    spec = importlib.util.spec_from_file_location(
        name, directory / "__init__.py", submodule_search_locations=[str(directory)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    for submodule in ("app", "_config", "_schema"):
        importlib.import_module(f"{name}.{submodule}")
    return module


@pytest.fixture
def server(workspaces, generate_rest, tmp_path, monkeypatch):
    """``server(**env)`` -> (TestClient, the app package's modules, the log of frames received)."""
    log = tmp_path / "frames"
    monkeypatch.setenv("FAKE_LOG", str(log))
    monkeypatch.setenv("FAKE_CONTROL", str(tmp_path / "control"))
    spec, config, out = generate_rest(workspaces("minimal"))
    clients = []

    def start(**env):
        for key, value in env.items():
            monkeypatch.setenv(key, value)
        package = load_app(out, distribution_name(config.rest.name), f"rest_app_{next(COUNTER)}")
        rest_config = package._config.RestConfig(model_command=[sys.executable, str(FAKE)])
        client = TestClient(package.app.create_app(rest_config))
        client.__enter__()
        clients.append(client)
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and client.get("/health").status_code != 200:
            time.sleep(0.05)
        return client, package, log

    yield start
    for client in clients:
        client.__exit__(None, None, None)


def frames(log: Path) -> list[str]:
    return log.read_text().split() if log.is_file() else []


def test_a_valid_request_reaches_the_model_and_its_answer_comes_back_as_it_is(server):
    client, _, log = server()
    answer = client.post("/predict", json=REQUEST)
    assert answer.status_code == 200 and answer.json() == {"outputs": {"y": 1}}
    assert client.post("/predict_batch", json=BATCH).json() == {"outputs": {"y": 1}}
    assert frames(log) == ["predict", "predict_batch"]


@pytest.mark.parametrize(
    ("route", "body", "path"),
    [
        ("/predict", {"inputs": {"x": "a"}, "parameters": {}}, "inputs.x"),
        ("/predict", {"inputs": {}, "parameters": {}}, "inputs.x"),
        ("/predict", {"inputs": {"x": 1, "z": 2}, "parameters": {}}, "inputs.z"),
        ("/predict_batch", {"inputs": {"x": 1}, "parameters": {}}, "inputs.x"),
    ],
)
def test_an_invalid_request_never_reaches_the_model_and_names_the_field(server, route, body, path):
    client, _, log = server()
    answer = client.post(route, json=body)
    assert answer.status_code == 422
    error = answer.json()["error"]
    assert error["code"] == "invalid_input" and path in [e["path"] for e in error["errors"]]
    assert frames(log) == []


def test_text_that_is_not_json_is_an_invalid_request(server):
    client, _, log = server()
    answer = client.post("/predict", content=b"{nope", headers={"Content-Type": "application/json"})
    assert answer.status_code == 422 and answer.json()["error"]["code"] == "invalid_input"
    assert frames(log) == []


def test_the_models_error_keeps_its_code_and_gets_its_status(server, tmp_path):
    client, _, _ = server()
    (tmp_path / "control").write_text("broken")
    answer = client.post("/predict", json=REQUEST)
    assert answer.status_code == 500
    assert answer.json() == {"error": {"code": "model_error", "message": "boom", "errors": []}}
    assert client.post("/predict", json=REQUEST).status_code == 200  # the session lives on


def test_health_and_metadata(server):
    client, _, _ = server()
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/metadata").json() == {"package": "m", "version": "1"}


def test_before_the_ready_frame_everything_answers_503(server):
    client, package, _ = server()
    backend = package.app.Backend(lambda: None)  # never started: still loading
    cold = TestClient(package.app.create_app(package._config.RestConfig(), backend))
    for path in ("/health", "/metadata"):
        answer = cold.get(path)
        assert answer.status_code == 503 and answer.json()["error"]["code"] == "environment_error"
    assert cold.post("/predict", json=REQUEST).status_code == 503


def test_a_model_that_cannot_load_makes_the_server_unhealthy_with_the_reason(
    workspaces, generate_rest, tmp_path, monkeypatch
):
    monkeypatch.setenv("FAKE_LOG", str(tmp_path / "frames"))
    monkeypatch.setenv("FAKE_START", "fail")
    spec, config, out = generate_rest(workspaces("minimal"))
    package = load_app(out, distribution_name(config.rest.name), f"rest_app_{next(COUNTER)}")
    rest_config = package._config.RestConfig(model_command=[sys.executable, str(FAKE)])
    with TestClient(package.app.create_app(rest_config)) as client:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and client.get("/health").json()["error"]["message"].endswith(
            "loading"
        ):
            time.sleep(0.05)
        answer = client.get("/health")
        assert answer.status_code == 503 and "no weights" in answer.json()["error"]["message"]
        monkeypatch.delenv("FAKE_START")  # the next request starts a new session
        assert client.post("/predict", json=REQUEST).status_code == 200
        assert client.get("/health").status_code == 200


def test_a_session_that_dies_gives_503_and_the_next_request_starts_a_new_one(server, tmp_path):
    client, _, log = server()
    (tmp_path / "control").write_text("crash")
    died = client.post("/predict", json=REQUEST)
    assert died.status_code == 503
    assert died.json()["error"] == {
        "code": "environment_error",
        "message": "serve session exited (code 7)",
        "errors": [],
    }
    assert client.post("/predict", json=REQUEST).status_code == 200
    assert client.get("/health").status_code == 200
    assert frames(log) == ["predict", "predict"]  # the second one is of the new session


def test_requests_are_handled_one_at_a_time(server, tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    client, _, log = server()
    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(lambda _: client.post("/predict", json=REQUEST).status_code, range(8)))
    assert answers == [200] * 8 and frames(log) == ["predict"] * 8


def test_the_openapi_schemas_are_the_exported_json_schemas(server):
    client, package, _ = server()
    document = client.get("/openapi.json").json()
    components = document["components"]["schemas"]
    ref = "#/components/schemas/{model}"
    for model in (package._schema.Request, package._schema.BatchRequest):
        exported = model.model_json_schema(ref_template=ref, mode="validation")
        defs = exported.pop("$defs", {})
        assert components[model.__name__] == exported
        assert all(components[name] == schema for name, schema in defs.items())
    for model in (package._schema.Response, package._schema.BatchResponse):
        exported = model.model_json_schema(ref_template=ref, mode="serialization")
        defs = exported.pop("$defs", {})
        assert components[model.__name__] == exported
        assert all(components[name] == schema for name, schema in defs.items())
    assert set(document["paths"]) == {"/predict", "/predict_batch", "/health", "/metadata"}
    body = document["paths"]["/predict_batch"]["post"]["requestBody"]["content"]["application/json"]
    assert body["schema"] == {"$ref": "#/components/schemas/BatchRequest"}


def test_the_config_default_to_the_loopback_and_come_from_the_environment(server):
    from importlib import import_module

    _, package, _ = server()
    config_module = import_module("servemi_inference_runtime.config")
    generated = package._config
    config, _ = config_module.load_config(generated.RestConfig, environ={}, read_files=False)
    assert (config.host, config.port) == ("127.0.0.1", 8000)
    assert config.model_command == ["/usr/bin/servemi-model-m", "serve", "--stdio"]
    prefix = generated.ENV_PREFIX
    config, _ = config_module.load_config(
        generated.RestConfig,
        environ={f"{prefix}__PORT": "9000", f"{prefix}__HOST": "0.0.0.0"},
        read_files=False,
    )
    assert (config.host, config.port) == ("0.0.0.0", 9000)
    with pytest.raises(Exception, match="unknown environment variable"):
        config_module.load_config(
            generated.RestConfig, environ={f"{prefix}__DEVICE": "cpu"}, read_files=False
        )


def test_the_config_page_lists_the_rest_config_as_the_class_has_them(server):
    """``scripts/gen_docs.py`` lists the REST config itself (design MVP-D-038): keep it in step."""
    import importlib.util

    _, package, _ = server()
    root = Path(__file__).parents[3] / "scripts" / "gen_docs.py"
    spec = importlib.util.spec_from_file_location("gen_docs", root)
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    fields = package._config.RestConfig.model_fields
    rows = {name: (default, text) for name, _, default, text in gen.REST_ROWS}
    for name in ("host", "port", "model_command"):
        assert fields[name].description == rows[name][1]
    assert str(fields["host"].default) == rows["host"][0]
    assert str(fields["port"].default) == rows["port"][0]
