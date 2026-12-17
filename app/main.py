"""Litestar composition root. Start with granian --interface asgi app.main:app."""

import os
from pathlib import Path

from litestar import Litestar, Request, Response
from litestar.di import Provide
from litestar.openapi import OpenAPIConfig
from litestar.openapi.plugins import ScalarRenderPlugin

from app import __version__
from app.api.client import LocalWorker, QueueFull, SocketWorker, Worker, WorkerUnavailable
from app.api.routes import route_handlers
from app.voices.catalog import ReplayError
from app.worker.protocol import MAX_REQUEST


def worker_error(request: Request, exc: Exception) -> Response:
    if isinstance(exc, ReplayError):
        return Response({"error": str(exc)}, status_code=422)
    if isinstance(exc, QueueFull):
        return Response({"error": "Очередь занята."}, status_code=429, headers={"Retry-After": "1"})
    return Response({"error": "Синтезатор недоступен."}, status_code=503)


def create_app(worker: Worker | None = None) -> Litestar:
    endpoint = os.environ.get("REPLAY_SOCKET")
    client = worker or (SocketWorker(Path(endpoint)) if endpoint else LocalWorker())
    return Litestar(
        route_handlers=route_handlers(),
        dependencies={"worker": Provide(lambda: client, sync_to_thread=False)},
        request_max_body_size=MAX_REQUEST,
        exception_handlers={error: worker_error for error in (ReplayError, WorkerUnavailable, QueueFull)},
        openapi_config=OpenAPIConfig(
            title="SAPI4 Replay", version=__version__, path="/docs", render_plugins=[ScalarRenderPlugin()]
        ),
    )


app = create_app()
