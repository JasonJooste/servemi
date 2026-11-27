"""The session client (MVP-V-010, R-REL-001, R-REL-004)."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pytest

from servemi_package_rest._runtime.session import SessionClient, SessionExited, SessionFailed

FAKE = Path(__file__).with_name("fake_session.py")


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_LOG", str(tmp_path / "log"))
    made = []

    def make():
        session = SessionClient([sys.executable, str(FAKE)])
        made.append(session)
        return session

    yield make
    for session in made:
        session.close()


def test_start_returns_the_ready_frame_with_the_metadata(client):
    ready = client().start()
    assert ready["wire_format"] == "1" and ready["metadata"] == {"package": "m", "version": "1"}


def test_a_request_gets_its_answer(client):
    session = client()
    session.start()
    kind, body = session.request("predict", b'{"inputs": {"x": 1}}')
    assert kind == "result" and json.loads(body) == {"outputs": {"y": 1}}
    kind, body = session.request("predict_batch", b"broken")
    assert kind == "error" and json.loads(body)["error"]["code"] == "model_error"


def test_a_model_that_dies_mid_request_is_an_error_of_that_request(client):
    session = client()
    session.start()
    with pytest.raises(SessionExited, match=r"serve session exited \(code 7\)") as caught:
        session.request("predict", b"crash")
    assert caught.value.returncode == 7 and not session.alive
    again = client()  # a new session starts normally
    again.start()
    assert again.request("predict", b"{}")[0] == "result"


def test_a_session_that_cannot_load_says_why(client, monkeypatch):
    monkeypatch.setenv("FAKE_START", "fail")
    with pytest.raises(SessionFailed, match="no weights") as caught:
        client().start()
    assert caught.value.returncode == 3 and caught.value.document["error"]["code"] == "environment_error"


def test_a_process_that_exits_before_ready_is_exited(tmp_path):
    session = SessionClient([sys.executable, "-c", "raise SystemExit(5)"])
    with pytest.raises(SessionExited, match=r"\(code 5\)"):
        session.start()


def test_ten_megabytes_on_stderr_do_not_block_the_session(client):
    session = client()
    session.start()
    started = time.monotonic()
    assert session.request("predict", b"noisy")[0] == "result"
    assert time.monotonic() - started < 20


def test_close_ends_a_session_whose_stdin_closes(client):
    session = client()
    session.start()
    assert session.close() == 0 and not session.alive
