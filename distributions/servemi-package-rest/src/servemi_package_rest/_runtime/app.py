# SPDX-License-Identifier: MIT-0
"""The REST server (MVP-V-015): FastAPI over the generated models, one serve session behind it.

A request is checked here, with the same models the model's own package uses, so an invalid one
never reaches the model (R-FUNC-INF-004); a valid one goes to the session as it came, and the
session's answer goes back as it came. Requests are handled one at a time (R-FUNC-PKG-009).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from collections.abc import AsyncIterator, Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError
from pydantic.json_schema import models_json_schema

from servemi_inference_runtime import codec_json as codec
from servemi_inference_runtime.config import load_config
from servemi_inference_runtime.wire import (
    EnvironmentFailure,
    InternalFailure,
    InvalidInput,
    ModelFailure,
    WireError,
    error_document,
    errors_from_validation,
)

from . import _schema as schema
from ._settings import MODEL_PACKAGE, PACKAGE, VERSION, RestConfig
from .session import SessionClient, SessionExited, SessionFailed, SessionProtocolError

__all__ = ["Backend", "create_app", "main"]

log = logging.getLogger("servemi.rest")
STATUS = {
    cls.code: cls.http_status for cls in (InvalidInput, ModelFailure, EnvironmentFailure, InternalFailure)
}
_REF = "#/components/schemas/{model}"
_ERROR = {
    "type": "object",
    "properties": {
        "error": {
            "type": "object",
            "properties": {
                "code": {"type": "string"},
                "message": {"type": "string"},
                "errors": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {"path": {"type": "string"}, "message": {"type": "string"}},
                        "required": ["path", "message"],
                    },
                },
            },
            "required": ["code", "message", "errors"],
        }
    },
    "required": ["error"],
}


def _failure(error: WireError) -> JSONResponse:
    return JSONResponse(error_document(error), status_code=error.http_status)


class Backend:
    """The model's serve session, and what the routes need to know about it.

    ``state`` is ``loading`` until the ``ready`` frame, then ``ready``; a session that ended is
    ``exited`` (or ``failed``, if it never loaded) and the next request starts a new one.
    """

    def __init__(self, make_client: Callable[[], SessionClient]) -> None:
        self._make = make_client
        self.client: SessionClient | None = None
        self.state = "loading"
        self.metadata: dict[str, Any] | None = None
        self.problem = "the model is loading"
        self.lock = asyncio.Lock()
        # One thread does everything with the session: the model's process asks to die with the
        # thread that started it (PR_SET_PDEATHSIG), so that thread has to outlive every request.
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="session")

    def start(self) -> None:
        """Start a session and wait for it (blocking: run it on a thread)."""
        self.state, self.problem = "loading", "the model is loading"
        client = self._make()
        try:
            ready = client.start()
        except SessionFailed as error:
            self.state, self.problem = "failed", f"the model failed to load: {error}"
        except SessionExited as error:
            self.state, self.problem = "failed", str(error)
        except SessionProtocolError as error:
            self.state, self.problem = "failed", f"the model's session is broken: {error}"
        else:
            self.client, self.metadata, self.state = client, ready.get("metadata"), "ready"
            log.info("the model is ready")
            return
        client.close()
        log.error(self.problem)

    def begin(self) -> None:
        """Start the first session in the background; ``/health`` is 503 until it is ready."""
        self.worker.submit(self.start)

    def close(self) -> None:
        if self.client is not None:
            self.worker.submit(self.client.close).result()
        self.worker.shutdown(wait=False)

    async def call(self, kind: str, body: bytes) -> tuple[int, bytes]:
        """``(status, body)`` of one request; never raises."""
        async with self.lock:
            if self.state in ("exited", "failed"):
                await asyncio.wrap_future(
                    self.worker.submit(self.start)
                )  # a new session, for this request to use
            if self.state != "ready" or self.client is None:
                return 503, _document(self.problem)
            try:
                answer, out = await asyncio.wrap_future(self.worker.submit(self.client.request, kind, body))
            except (SessionExited, SessionProtocolError) as error:
                self.state, self.problem = "exited", str(error)
                self.worker.submit(self.client.close)
                return 503, _document(str(error))
        if answer == "result":
            return 200, out
        try:
            code = json.loads(out)["error"]["code"]
        except (ValueError, KeyError, TypeError):
            code = "internal_error"
        return STATUS.get(code, 500), out


def _document(message: str) -> bytes:
    return json.dumps(error_document(EnvironmentFailure(message)), separators=(",", ":")).encode("utf-8")


def _check(body: bytes, batch: bool) -> None:
    """Fail with :class:`InvalidInput` unless ``body`` is a valid request of the model's schema."""
    try:
        codec.decode(body, schema.BatchRequest if batch else schema.Request)
    except ValidationError as error:
        errors = errors_from_validation(error)
        detail = "; ".join(f"{e['path']}: {e['message']}" if e["path"] else e["message"] for e in errors)
        raise InvalidInput(f"invalid request: {detail}", errors) from None


def _route(name: str, response: str) -> dict[str, Any]:
    ref = {"$ref": f"#/components/schemas/{name}"}
    error = {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorDocument"}}}}
    return {
        "openapi_extra": {
            "requestBody": {"required": True, "content": {"application/json": {"schema": ref}}}
        },
        "responses": {
            200: {
                "description": "the model's outputs",
                "content": {"application/json": {"schema": {"$ref": f"#/components/schemas/{response}"}}},
            },
            422: {"description": "the request is not valid", **error},
            500: {"description": "the model failed", **error},
            503: {"description": "the model is not available", **error},
        },
    }


def create_app(config: RestConfig, backend: Backend | None = None) -> FastAPI:
    command = list(config.model_command)
    backend = backend or Backend(lambda: SessionClient(command))

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        backend.begin()
        yield
        backend.close()

    app = FastAPI(
        title=f"{PACKAGE}: {MODEL_PACKAGE} over HTTP",
        version=VERSION,
        lifespan=lifespan,
        description=(
            f"A REST server for `{MODEL_PACKAGE}`. It has no authentication: it listens on the loopback "
            "address unless it is set otherwise, and anything that can reach it can use the model."
        ),
    )

    async def answer(request: Request, kind: str) -> Response:
        body = await request.body()
        try:
            _check(body, batch=kind == "predict_batch")
        except WireError as error:
            return _failure(error)
        status, out = await backend.call(kind, body)
        return Response(content=out, status_code=status, media_type="application/json")

    @app.post("/predict", summary="One item", **_route("Request", "Response"))
    async def predict(request: Request) -> Response:
        return await answer(request, "predict")

    @app.post("/predict_batch", summary="A batch of items", **_route("BatchRequest", "BatchResponse"))
    async def predict_batch(request: Request) -> Response:
        return await answer(request, "predict_batch")

    @app.get("/health", summary="200 once the model is loaded, 503 while it loads")
    async def health() -> Response:
        if backend.state == "ready":
            return JSONResponse({"status": "ok"})
        return JSONResponse(json.loads(_document(backend.problem)), status_code=503)

    @app.get("/metadata", summary="The model package's identity (its --version, as JSON)")
    async def metadata() -> Response:
        if backend.state == "ready" and backend.metadata is not None:
            return JSONResponse(backend.metadata)
        return JSONResponse(json.loads(_document(backend.problem)), status_code=503)

    @app.exception_handler(Exception)
    async def unexpected(_: Request, error: Exception) -> JSONResponse:
        return _failure(InternalFailure(f"{type(error).__name__}: {error}"))

    def openapi() -> dict[str, Any]:
        if app.openapi_schema is None:
            document = get_openapi(
                title=app.title, version=app.version, description=app.description, routes=app.routes
            )
            _, defs = models_json_schema(
                [
                    (schema.Request, "validation"),
                    (schema.BatchRequest, "validation"),
                    (schema.Response, "serialization"),
                    (schema.BatchResponse, "serialization"),
                ],
                ref_template=_REF,
            )
            schemas = document.setdefault("components", {}).setdefault("schemas", {})
            schemas.update(defs.get("$defs", {}))
            schemas["ErrorDocument"] = _ERROR
            app.openapi_schema = document
        return app.openapi_schema

    app.openapi = openapi  # type: ignore[method-assign]
    return app


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=PACKAGE, description=f"The REST server of {MODEL_PACKAGE}.")
    parser.add_argument("--version", action="store_true", help="print the version and exit")
    parser.add_argument("--config", action="append", default=[], type=Path, metavar="FILE")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.version:
        print(f"{PACKAGE} {VERSION}\nserves {MODEL_PACKAGE}")
        return 0
    try:
        config, warnings = load_config(RestConfig, config_files=args.config)
    except WireError as error:
        print(f"{PACKAGE}: {error.message}", file=sys.stderr)
        return error.exit_code
    logging.basicConfig(
        level=getattr(logging, config.log.level.upper()),
        format="%(levelname)s %(name)s: %(message)s" if config.log.format == "text" else "%(message)s",
        stream=sys.stderr,
    )
    for warning in warnings:
        log.warning(warning)
    import uvicorn

    uvicorn.run(create_app(config), host=config.host, port=config.port, log_config=None)
    return 0
